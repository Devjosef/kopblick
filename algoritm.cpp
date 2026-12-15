#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <random>
#include <string>
#include <thread>
#include <vector>

namespace kopblick {

// Styrmodellens antaganden vid beräkning
namespace forks {
inline constexpr bool kSignedRateShock = true; // Tillåter även räntesänkning i simuleringen
inline constexpr bool kApplyStressFactorToNonTomtratt = false;
inline constexpr bool kUseNearestRankPercentile = true;
}

enum class RiskLevel {
    Low,
    Medium,
    High,
    Critical
};

struct Input {
    double price = 0.0;
    double down_payment = 0.0;
    double monthly_fee = 0.0;
    double monthly_gross_income = 0.0;
    double current_interest = 0.035;

    int borrowers = 1;
    int adults_in_household = 1;
    int children_in_household = 0;

    double association_debt_per_sqm = 0.0;
    double apartment_sqm = 0.0;
    std::optional<double> exact_drift_ratio; // Andel av månadsavgiften som går till drift (inte ränta/amortering)
    std::optional<double> exact_loan_renewal_rate; // Andel av föreningens lån som omsätts per år

    bool is_tomtratt = false;
    double renovation_risk_factor = 0.0; // 0 = inget behov, 1 = fullt renoveringsbehov
    bool has_commercial_revenue = false;
    bool has_rental_apartments = false;

    double municipal_tax_rate = 0.3238;
    double capital_income_per_person_yearly = 0.0;

    int borrowers_over_66 = 0;

    bool newly_produced_first_acquirer = false;
    bool amortization_exemption_approved = false;
    int years_since_purchase = 0;

    std::optional<double> property_value_for_ltv; // Omvärderat värde vid beräkning av belåningsgrad
};

struct Decision {
    std::string verdict;
    RiskLevel risk = RiskLevel::Critical;

    double expected_monthly_cost = 0.0;
    double p95_monthly_cost = 0.0; // Kostnad som underskrids i 95 % av simuleringarna
    double probability_within_budget = 0.0;
    double stress_scenario_monthly_cost = 0.0;
    double budget_margin_ratio = 0.0; // Hur mycket av spannet mellan snitt och stress som budgeten täcker (0–1)
    double monthly_budget_after_living_costs = 0.0;

    std::string risk_reason;
    std::string main_driver;
    std::string validation_error;

    std::vector<std::string> recommended_actions;
};

struct Config {
    double prisbasbelopp = 59'200.0; // Inkomstår 2026

    double brytpunkt_under_66 = 660'400.0; // Inkomstår 2026
    double brytpunkt_over_66 = 760'500.0;  // Inkomstår 2026

    double statlig_skatt = 0.20; // 20 % över brytpunkt

    double ranteavdrag_low = 0.30;  // 30 % upp till tröskelvärde
    double ranteavdrag_high = 0.21; // 21 % över tröskelvärde
    double ranteavdrag_threshold = 100'000.0;

    double capital_income_tax_rate = 0.30; // 30 % kapitalskatt

    double max_ltv = 0.90;

    double amortization_rate_above_70 = 0.02;
    double amortization_rate_50_to_70 = 0.01;
    double amortization_rate_at_or_below_50 = 0.00;

    int new_production_exemption_max_years = 5;

    double default_drift_ratio = 0.40;
    double default_loan_renewal_rate = 0.35;

    double renovation_cost_per_sqm_at_full_risk = 5'000.0;

    double commercial_revenue_risk_reduction = 0.05;
    double rental_apartment_risk_reduction = 0.10;

    double living_cost_first_adult = 11'500.0;
    double living_cost_additional_adult = 8'500.0;
    double living_cost_child = 3'800.0;

    std::size_t simulations = 10'000;
    std::size_t max_simulations = 1'000'000;
    std::size_t parallel_threshold = 50'000;

    double rate_shock_mean_add = 0.01; // Genomsnittligt räntepåslag i simuleringen
    double rate_shock_std = 0.015; // Spridning (standardavvikelse) på räntan

    double fee_inflation_min = 1.00;
    double fee_inflation_max = 1.08;

    double stress_rate_absolute_add = 0.04;
    double stress_rate_floor = 0.08;

    double tomtratt_stress_factor = 1.35;
    double tomtratt_normal_factor = 1.15;
};

class Motor {
public:
    Config config;

    Decision evaluate(const Input& input) const {
        Decision decision;

        const std::string validation_error = validate(input);
        if (!validation_error.empty()) {
            decision.verdict = "Felaktiga indata.";
            decision.validation_error = validation_error;
            decision.risk_reason = "Kan inte beräkna på grund av ogiltiga indata.";
            return decision;
        }

        const BorrowerTaxResult taxes = calculate_borrower_taxes(input);
        const double net_income = calculate_net_income(taxes);
        const double living_costs = calculate_living_costs(
            input.adults_in_household,
            input.children_in_household
        );

        const double monthly_budget = net_income - living_costs;
        decision.monthly_budget_after_living_costs = monthly_budget;

        const double loan = input.price - input.down_payment;

        if (loan <= 0.0) {
            decision.verdict = "Inget lån krävs.";
            decision.risk = RiskLevel::Low;
            decision.expected_monthly_cost = input.monthly_fee;
            decision.p95_monthly_cost = input.monthly_fee;
            decision.stress_scenario_monthly_cost = input.monthly_fee;
            decision.probability_within_budget =
                input.monthly_fee <= monthly_budget ? 100.0 : 0.0;
            decision.budget_margin_ratio =
                input.monthly_fee <= monthly_budget ? 1.0 : 0.0;
            decision.risk_reason = "Ingen ränterisk modelleras utan bolån.";
            decision.main_driver = "Månadsavgift";
            decision.recommended_actions = {
                "Följ föreningens ekonomi och renoveringsplaner.",
                "Behåll en sparbuffert."
            };
            return decision;
        }

        const double drift_ratio =
            input.exact_drift_ratio.value_or(config.default_drift_ratio);
        const double loan_renewal_rate =
            input.exact_loan_renewal_rate.value_or(config.default_loan_renewal_rate);

        const double tomtratt_normal_factor =
            input.is_tomtratt ? config.tomtratt_normal_factor : 1.0;

        // Lokal- och hyresintäkter sänker den uppskattade skuldrisken i föreningen
        double association_risk_mitigation = 1.0;
        if (input.has_commercial_revenue) {
            association_risk_mitigation -= config.commercial_revenue_risk_reduction;
        }
        if (input.has_rental_apartments) {
            association_risk_mitigation -= config.rental_apartment_risk_reduction;
        }

        // Lägger på framtida renoveringsbehov på föreningens nuvarande skuld
        const double projected_renovation_debt_per_sqm =
            input.renovation_risk_factor *
            config.renovation_cost_per_sqm_at_full_risk;

        const double effective_association_debt_per_sqm =
            (input.association_debt_per_sqm +
             projected_renovation_debt_per_sqm) *
            association_risk_mitigation;

        const double indirect_association_debt =
            effective_association_debt_per_sqm * input.apartment_sqm;

        const double amortization_rate = calculate_amortization_rate(input);
        const double base_capital_component =
            input.monthly_fee * (1.0 - drift_ratio);

        const std::size_t simulation_count = config.simulations;
        std::vector<double> simulated_costs(simulation_count);

        constexpr std::size_t block_size = 1024;
        const std::size_t block_count =
            (simulation_count + block_size - 1) / block_size;

        // Deterministiska slumpfrön per block ger samma resultat oavsett trådantal på samma
        // standardbibliotek; std::normal_distribution kan dock skilja mellan olika C++-standardbibliotek.
        const auto run_block = [&](const std::size_t block_index) {
            std::mt19937_64 generator(
                0x9E3779B97F4A7C15ULL ^
                (block_index * 0xBF58476D1CE4E5B9ULL)
            );

            std::normal_distribution<double> interest_distribution(
                input.current_interest + config.rate_shock_mean_add,
                config.rate_shock_std
            );

            std::uniform_real_distribution<double> fee_inflation_distribution(
                config.fee_inflation_min,
                config.fee_inflation_max
            );

            const std::size_t begin = block_index * block_size;
            const std::size_t end =
                std::min(simulation_count, begin + block_size);

            for (std::size_t i = begin; i < end; ++i) {
                const double simulated_rate =
                    std::max(0.0, interest_distribution(generator));

                const double rate_change = forks::kSignedRateShock
                    ? simulated_rate - input.current_interest
                    : std::max(0.0, simulated_rate - input.current_interest);

                const double operating_fee_component =
                    input.monthly_fee *
                    drift_ratio *
                    fee_inflation_distribution(generator) *
                    tomtratt_normal_factor;

                // Ränteförändring på föreningens lån slår igenom på avgiften i takt med låneomsättningen
                const double association_interest_component =
                    indirect_association_debt *
                    rate_change *
                    loan_renewal_rate /
                    12.0;

                const double simulated_fee =
                    std::max(
                        0.0,
                        operating_fee_component +
                        base_capital_component +
                        association_interest_component
                    );

                simulated_costs[i] = calculate_monthly_cost(
                    loan,
                    simulated_rate,
                    amortization_rate,
                    simulated_fee,
                    taxes,
                    input.capital_income_per_person_yearly
                );
            }
        };

        const unsigned int hardware_threads =
            std::max(1u, std::thread::hardware_concurrency());

        if (simulation_count < config.parallel_threshold || hardware_threads == 1) {
            for (std::size_t block = 0; block < block_count; ++block) {
                run_block(block);
            }
        } else {
            const std::size_t thread_count =
                std::min<std::size_t>(hardware_threads, block_count);

            std::vector<std::jthread> workers;
            workers.reserve(thread_count);

            for (std::size_t thread_index = 0;
                 thread_index < thread_count;
                 ++thread_index) {
                workers.emplace_back([&, thread_index] {
                    for (std::size_t block = thread_index;
                         block < block_count;
                         block += thread_count) {
                        run_block(block);
                    }
                });
            }
        }

        double cost_sum = 0.0;
        std::size_t within_budget_count = 0;

        for (const double cost : simulated_costs) {
            cost_sum += cost;

            if (cost <= monthly_budget) {
                ++within_budget_count;
            }
        }

        const double expected_cost = cost_sum /
            static_cast<double>(simulation_count);

        const std::size_t p95_index = calculate_percentile_index(
            simulation_count,
            0.95
        );

        std::nth_element(
            simulated_costs.begin(),
            simulated_costs.begin() + static_cast<std::ptrdiff_t>(p95_index),
            simulated_costs.end()
        );

        const double p95_cost = simulated_costs[p95_index];

        decision.expected_monthly_cost = expected_cost;
        decision.p95_monthly_cost = p95_cost;
        decision.probability_within_budget =
            100.0 * static_cast<double>(within_budget_count) /
            static_cast<double>(simulation_count);

        // Stresstest vid hög ränta (minst 8 %) och ev. tomträttspåslag
        const double stress_rate = std::max(
            input.current_interest + config.stress_rate_absolute_add,
            config.stress_rate_floor
        );

        const double stress_rate_change = forks::kSignedRateShock
            ? stress_rate - input.current_interest
            : std::max(0.0, stress_rate - input.current_interest);

        const double non_tomtratt_stress_factor =
            forks::kApplyStressFactorToNonTomtratt
                ? config.tomtratt_normal_factor
                : 1.0;

        const double stress_fee_factor = input.is_tomtratt
            ? config.tomtratt_stress_factor
            : non_tomtratt_stress_factor;

        const double stress_fee =
            input.monthly_fee *
            drift_ratio *
            stress_fee_factor +
            base_capital_component +
            indirect_association_debt *
            stress_rate_change *
            loan_renewal_rate /
            12.0;

        decision.stress_scenario_monthly_cost = calculate_monthly_cost(
            loan,
            stress_rate,
            amortization_rate,
            std::max(0.0, stress_fee),
            taxes,
            input.capital_income_per_person_yearly
        );

        const double stress_range =
            decision.stress_scenario_monthly_cost - expected_cost;

        decision.budget_margin_ratio =
            stress_range <= 1e-9
                ? (monthly_budget >= expected_cost ? 1.0 : 0.0)
                : std::clamp(
                      (monthly_budget - expected_cost) / stress_range,
                      0.0,
                      1.0
                  );

        classify_risk(decision, input, loan, amortization_rate);

        return decision;
    }

private:
    struct BorrowerTax {
        double gross_yearly_income = 0.0;
        double grundavdrag = 0.0;
        double jobbskatteavdrag = 0.0;
        double income_tax = 0.0;
        double capital_income_tax = 0.0;
        double total_tax = 0.0;
    };

    struct BorrowerTaxResult {
        std::vector<BorrowerTax> borrowers;
        double monthly_net_income = 0.0;
    };

    static double round_down_to_hundred(const double value) noexcept {
        return std::floor(value / 100.0) * 100.0;
    }

    static double round_up_to_hundred(const double value) noexcept {
        return std::ceil(value / 100.0) * 100.0;
    }

    // Skatteverkets grundavdrag under 66 år (25 100 kr lågt, max 45 600 kr, lägst 17 400 kr för 2026)
    double calculate_grundavdrag_under_66(
        const double annual_forvarvsinkomst
    ) const noexcept {
        const double ffi =
            round_down_to_hundred(std::max(0.0, annual_forvarvsinkomst));

        const double pbb = config.prisbasbelopp;

        double grundavdrag = 0.0;

        if (ffi <= 0.99 * pbb) {
            grundavdrag = std::min(0.423 * pbb, ffi);
        } else if (ffi <= 2.72 * pbb) {
            grundavdrag = 0.225 * pbb + 0.20 * ffi;
        } else if (ffi <= 3.11 * pbb) {
            grundavdrag = 0.770 * pbb;
        } else if (ffi <= 7.88 * pbb) {
            grundavdrag = std::max(
                0.293 * pbb,
                1.081 * pbb - 0.10 * ffi
            );
        } else {
            grundavdrag = 0.293 * pbb;
        }

        return round_up_to_hundred(std::max(0.0, grundavdrag));
    }

    // Förenklad kurva för förhöjt grundavdrag (66+); Skatteverkets 2026-nivåer är 65 800 kr lågt,
    // max 179 100 kr och lägst 117 500 kr vid höga inkomster. Bör ersättas med fullständig tabell/formel.
    double calculate_grundavdrag_over_66(
        const double annual_forvarvsinkomst
    ) const noexcept {
        const double ffi =
            round_down_to_hundred(std::max(0.0, annual_forvarvsinkomst));

        const double pbb = config.prisbasbelopp;
        double grundavdrag = 0.0;

        if (ffi <= 1.11 * pbb) {
            grundavdrag = std::min(1.11 * pbb, ffi);
        } else if (ffi <= 2.72 * pbb) {
            grundavdrag = 1.11 * pbb;
        } else if (ffi <= 4.36 * pbb) {
            grundavdrag = 1.11 * pbb + 0.148 * (ffi - 2.72 * pbb);
        } else if (ffi <= 7.88 * pbb) {
            grundavdrag = std::max(
                117'500.0,
                1.352 * pbb + 0.105 * (ffi - 4.36 * pbb)
            );
        } else {
            grundavdrag = std::max(117'500.0, 1.722 * pbb);
        }

        return round_up_to_hundred(std::max(0.0, grundavdrag));
    }

    // Förenklad beräkning av jobbskatteavdrag under 66 år
    double calculate_jobbskatteavdrag_under_66(
        const double annual_forvarvsinkomst,
        const double grundavdrag,
        const double municipal_tax_rate
    ) const noexcept {
        const double pbb = config.prisbasbelopp;
        const double income =
            round_down_to_hundred(std::max(0.0, annual_forvarvsinkomst));

        double base = 0.0;

        if (income <= 0.91 * pbb) {
            base = income - grundavdrag;
        } else if (income <= 3.24 * pbb) {
            base =
                0.91 * pbb +
                0.3874 * (income - 0.91 * pbb) -
                grundavdrag;
        } else if (income <= 8.08 * pbb) {
            base =
                1.813 * pbb +
                0.251 * (income - 3.24 * pbb) -
                grundavdrag;
        } else {
            base = 3.027 * pbb - grundavdrag;
        }

        const double reduction = std::max(0.0, base) * municipal_tax_rate;
        return reduction;
    }

    // Fördelar hushållets bruttoinkomst jämnt mellan låntagarna och beräknar skatt per person
    BorrowerTaxResult calculate_borrower_taxes(const Input& input) const {
        const int borrower_count = std::max(1, input.borrowers);

        const double gross_income_per_borrower_yearly =
            (input.monthly_gross_income /
             static_cast<double>(borrower_count)) * 12.0;

        BorrowerTaxResult result;
        result.borrowers.reserve(static_cast<std::size_t>(borrower_count));

        for (int borrower_index = 0;
             borrower_index < borrower_count;
             ++borrower_index) {
            BorrowerTax borrower;

            borrower.gross_yearly_income =
                gross_income_per_borrower_yearly;

            const bool is_over_66 =
                borrower_index < input.borrowers_over_66;

            borrower.grundavdrag = is_over_66
                ? calculate_grundavdrag_over_66(borrower.gross_yearly_income)
                : calculate_grundavdrag_under_66(borrower.gross_yearly_income);

            const double taxable_income =
                std::max(
                    0.0,
                    borrower.gross_yearly_income - borrower.grundavdrag
                );

            const double brytpunkt = is_over_66
                ? config.brytpunkt_over_66
                : config.brytpunkt_under_66;

            const double state_tax =
                std::max(
                    0.0,
                    borrower.gross_yearly_income - brytpunkt
                ) * config.statlig_skatt;

            borrower.income_tax =
                taxable_income * input.municipal_tax_rate + state_tax;

            if (!is_over_66) {
                borrower.jobbskatteavdrag =
                    calculate_jobbskatteavdrag_under_66(
                        borrower.gross_yearly_income,
                        borrower.grundavdrag,
                        input.municipal_tax_rate
                    );

                borrower.income_tax =
                    std::max(
                        0.0,
                        borrower.income_tax - borrower.jobbskatteavdrag
                    );
            } else {
                // Förenkling: jobbskatteavdrag för 66+ (arbetsinkomst) är inte implementerat här,
                // vilket kan underskatta nettolönen för låntagare över 66 år som har arbetsinkomst.
                borrower.jobbskatteavdrag = 0.0;
            }

            borrower.capital_income_tax =
                std::max(
                    0.0,
                    input.capital_income_per_person_yearly
                ) * config.capital_income_tax_rate;

            borrower.total_tax =
                borrower.income_tax + borrower.capital_income_tax;

            result.borrowers.push_back(borrower);
        }

        double yearly_net_income = 0.0;

        for (const BorrowerTax& borrower : result.borrowers) {
            yearly_net_income +=
                borrower.gross_yearly_income +
                input.capital_income_per_person_yearly -
                borrower.total_tax;
        }

        result.monthly_net_income =
            yearly_net_income / 12.0;

        return result;
    }

    static double calculate_net_income(
        const BorrowerTaxResult& taxes
    ) noexcept {
        return taxes.monthly_net_income;
    }

    static double calculate_living_costs(
        const int adults,
        const int children,
        const Config& config
    ) noexcept {
        const int additional_adults = std::max(0, adults - 1);

        return config.living_cost_first_adult +
               additional_adults * config.living_cost_additional_adult +
               children * config.living_cost_child;
    }

    double calculate_living_costs(
        const int adults,
        const int children
    ) const noexcept {
        return calculate_living_costs(adults, children, config);
    }

    // Amorteringskrav utifrån belåningsgrad (2 % över 70 %, 1 % över 50 % eller 0 % vid godkänt nyproduktionsundantag)
    double calculate_amortization_rate(const Input& input) const noexcept {
        if (input.newly_produced_first_acquirer &&
            input.amortization_exemption_approved &&
            input.years_since_purchase <
                config.new_production_exemption_max_years) {
            return config.amortization_rate_at_or_below_50;
        }

        const double property_value =
            input.property_value_for_ltv.value_or(input.price);

        if (property_value <= 0.0) {
            return config.amortization_rate_at_or_below_50;
        }

        const double loan = input.price - input.down_payment;
        const double ltv = loan / property_value;

        if (ltv > 0.70) {
            return config.amortization_rate_above_70;
        }

        if (ltv > 0.50) {
            return config.amortization_rate_50_to_70;
        }

        return config.amortization_rate_at_or_below_50;
    }

    double calculate_monthly_cost(
        const double loan,
        const double interest_rate,
        const double amortization_rate,
        const double monthly_fee,
        const BorrowerTaxResult& taxes,
        const double capital_income_per_person_yearly
    ) const noexcept {
        const int borrower_count =
            static_cast<int>(taxes.borrowers.size());

        const double interest_per_borrower_yearly =
            loan * interest_rate /
            static_cast<double>(borrower_count);

        double after_tax_interest_total = 0.0;

        for (const BorrowerTax& borrower : taxes.borrowers) {
            const double capital_income =
                std::max(0.0, capital_income_per_person_yearly);

            const double capital_deficit =
                std::max(
                    0.0,
                    interest_per_borrower_yearly - capital_income
                );

            // Ränteavdrag (30 % upp till 100 000 kr i underskott och 21 % däröver) begränsat av betald skatt
            const double deduction =
                std::min(capital_deficit, config.ranteavdrag_threshold) *
                    config.ranteavdrag_low +
                std::max(
                    0.0,
                    capital_deficit - config.ranteavdrag_threshold
                ) * config.ranteavdrag_high;

            const double tax_reduction =
                std::min(deduction, borrower.income_tax);

            const double after_tax_interest =
                capital_deficit - tax_reduction;

            after_tax_interest_total += after_tax_interest;
        }

        const double monthly_interest =
            after_tax_interest_total / 12.0;

        const double monthly_amortization =
            loan * amortization_rate / 12.0;

        return monthly_interest + monthly_amortization + monthly_fee;
    }

   static std::size_t calculate_percentile_index(
        const std::size_t count,
        const double percentile
    ) noexcept {
        if (count == 0) {
            return 0;
        }

        if constexpr (forks::kUseNearestRankPercentile) {
            const double index =
                std::ceil(percentile * static_cast<double>(count)) - 1.0;

            return static_cast<std::size_t>(
                std::clamp(index, 0.0, static_cast<double>(count - 1))
            );
        } else {
            return static_cast<std::size_t>(
                percentile * static_cast<double>(count)
            );
        }
    }

    static void classify_risk(
        Decision& decision,
        const Input& input,
        const double loan,
        const double amortization_rate
    ) {
        const double current_interest_component =
            loan * input.current_interest / 12.0;

        const double amortization_component =
            loan * amortization_rate / 12.0;

        const double fee_component = input.monthly_fee;

        if (current_interest_component >= fee_component &&
            current_interest_component >= amortization_component) {
            decision.main_driver = "Räntekostnad";
        } else if (fee_component >= current_interest_component &&
                   fee_component >= amortization_component) {
            decision.main_driver = "Månadsavgift";
        } else {
            decision.main_driver = "Amortering";
        }

        const double probability =
            decision.probability_within_budget;

        const double margin =
            decision.budget_margin_ratio;

        if (probability < 40.0 || margin < 0.20) {
            decision.risk = RiskLevel::Critical;
            decision.verdict =
                "Avstå eller förhandla – hög risk för överbelastad budget.";
            decision.risk_reason =
                "Kostnaden överskrider budgeten i en stor andel av scenarierna.";
            decision.recommended_actions = {
                "Sänk lånebeloppet eller öka kontantinsatsen.",
                "Undersök om fler låntagare kan ingå.",
                "Granska föreningens skuld, renoveringsplaner och avgiftsutveckling."
            };
        } else if (probability < 65.0 || margin < 0.50) {
            decision.risk = RiskLevel::High;
            decision.verdict =
                "Förhöjd risk – snäva marginaler vid ogynnsamma scenarier.";
            decision.risk_reason =
                "Kostnaden blir för hög i många simuleringar.";
            decision.recommended_actions = {
                "Planera för högre ränta och avgifter.",
                "Granska föreningens renoveringsplaner.",
                "Bygg upp en sparbuffert."
            };
        } else if (margin < 0.75) {
            decision.risk = RiskLevel::Medium;
            decision.verdict =
                "Godkänt köp – rimliga marginaler.";
            decision.risk_reason =
                "Kostnaden är hanterbar i de flesta scenarier.";
            decision.recommended_actions = {
                "Följ föreningens årsredovisning.",
                "Behåll en sparbuffert."
            };
        } else {
            decision.risk = RiskLevel::Low;
            decision.verdict =
                "Sunt köp – goda marginaler.";
            decision.risk_reason =
                "Kostnaden ryms inom budgeten i nästan alla scenarier.";
            decision.recommended_actions = {
                "Följ föreningens ekonomi.",
                "Behåll en sparbuffert."
            };
        }
    }

    std::string validate(const Input& input) const {
        const auto invalid = [](const double value) {
            return !std::isfinite(value);
        };

        const double values_to_check[] = {
            input.price,
            input.down_payment,
            input.monthly_fee,
            input.monthly_gross_income,
            input.current_interest,
            input.association_debt_per_sqm,
            input.apartment_sqm,
            input.renovation_risk_factor,
            input.municipal_tax_rate,
            input.capital_income_per_person_yearly
        };

        for (const double value : values_to_check) {
            if (invalid(value)) {
                return "Ett numeriskt värde är ogiltigt.";
            }
        }

        if (input.property_value_for_ltv &&
            invalid(*input.property_value_for_ltv)) {
            return "Fastighetsvärdet är ogiltigt.";
        }

        if (input.price <= 0.0) {
            return "Priset måste vara större än noll.";
        }

        if (input.down_payment < 0.0) {
            return "Kontantinsatsen får inte vara negativ.";
        }

        if (input.down_payment > input.price) {
            return "Kontantinsatsen får inte överstiga priset.";
        }

        const double property_value =
            input.property_value_for_ltv.value_or(input.price);

        if (property_value <= 0.0) {
            return "Fastighetsvärdet för belåningsgrad måste vara större än noll.";
        }

        const double loan = input.price - input.down_payment;
        const double ltv = loan / property_value;

        if (ltv > config.max_ltv + 1e-12) {
            return "Belåningsgraden överstiger bolånetaket.";
        }

        if (input.monthly_fee < 0.0) {
            return "Månadsavgiften får inte vara negativ.";
        }

        if (input.monthly_gross_income <= 0.0) {
            return "Månadsinkomsten måste vara positiv.";
        }

        if (input.current_interest < 0.0 ||
            input.current_interest > 0.25) {
            return "Räntan måste vara mellan 0 och 25 procent.";
        }

        if (input.borrowers < 1) {
            return "Minst en låntagare krävs.";
        }

        if (input.adults_in_household < input.borrowers) {
            return "Antal vuxna kan inte vara färre än antal låntagare.";
        }

        if (input.borrowers_over_66 < 0 ||
            input.borrowers_over_66 > input.borrowers) {
            return "Antal låntagare över 66 år är ogiltigt.";
        }

        if (input.children_in_household < 0) {
            return "Antal barn får inte vara negativt.";
        }

        if (input.apartment_sqm <= 0.0) {
            return "Ytan måste vara större än noll.";
        }

        if (input.association_debt_per_sqm < 0.0) {
            return "Föreningens skuld per kvadratmeter får inte vara negativ.";
        }

        if (input.renovation_risk_factor < 0.0 ||
            input.renovation_risk_factor > 1.0) {
            return "Renoveringsrisken måste vara mellan 0 och 1.";
        }

        if (input.municipal_tax_rate < 0.0 ||
            input.municipal_tax_rate > 0.60) {
            return "Kommunalskatten måste vara mellan 0 och 60 procent.";
        }

        if (input.capital_income_per_person_yearly < 0.0) {
            return "Kapitalinkomsten får inte vara negativ.";
        }

        if (input.years_since_purchase < 0 ||
            input.years_since_purchase > 100) {
            return "Antal år sedan köpet är ogiltigt.";
        }

        if (input.exact_drift_ratio &&
            (!std::isfinite(*input.exact_drift_ratio) ||
             *input.exact_drift_ratio < 0.0 ||
             *input.exact_drift_ratio > 1.0)) {
            return "Driftandelen måste vara mellan 0 och 1.";
        }

        if (input.exact_loan_renewal_rate &&
            (!std::isfinite(*input.exact_loan_renewal_rate) ||
             *input.exact_loan_renewal_rate < 0.0 ||
             *input.exact_loan_renewal_rate > 1.0)) {
            return "Förnyelseandelen måste vara mellan 0 och 1.";
        }

        if (config.simulations < 100) {
            return "För få simuleringar.";
        }

        if (config.simulations > config.max_simulations) {
            return "För många simuleringar.";
        }

        return "";
    }
};

}
