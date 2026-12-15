#include <cassert>
#include <cmath>
#include <iostream>
#include <stdexcept>
#include "../algoritm.cpp"

using namespace kopblick;

bool approx_equal(const double a, const double b, const double epsilon = 0.01) {
    return std::abs(a - b) < epsilon;
}

void test_validation() {
    Motor motor;

    // Test 1: Ogiltigt pris (0 kr)
    Input in1;
    in1.price = 0.0;
    const Decision res1 = motor.evaluate(in1);
    assert(res1.risk == RiskLevel::Critical);
    assert(!res1.validation_error.empty());
    assert(approx_equal(res1.expected_monthly_cost, 0.0));

    // Test 2: Negativ kontantinsats
    Input in2;
    in2.price = 3'000'000.0;
    in2.down_payment = -50'000.0;
    in2.monthly_fee = 4'000.0;
    in2.monthly_gross_income = 40'000.0;
    in2.apartment_sqm = 50.0;
    const Decision res2 = motor.evaluate(in2);
    assert(res2.risk == RiskLevel::Critical);
    assert(!res2.validation_error.empty());

    // Test 3: Negativ bruttoinkomst
    Input in3;
    in3.price = 3'000'000.0;
    in3.down_payment = 450'000.0;
    in3.monthly_fee = 4'000.0;
    in3.monthly_gross_income = -10'000.0;
    in3.apartment_sqm = 50.0;
    const Decision res3 = motor.evaluate(in3);
    assert(res3.risk == RiskLevel::Critical);
    assert(!res3.validation_error.empty());

    std::cout << "[OK] Test: Indatavalidering fungerar.\n";
}

void test_zero_loan() {
    Motor motor;
    Input in;
    in.price = 2'000'000.0;
    in.down_payment = 2'000'000.0;
    in.monthly_fee = 4'000.0;
    in.monthly_gross_income = 40'000.0;
    in.borrowers = 1;
    in.adults_in_household = 1;
    in.children_in_household = 0;
    in.apartment_sqm = 50.0;

    const Decision res = motor.evaluate(in);

    assert(res.risk == RiskLevel::Low);
    assert(res.probability_within_budget > 99.0);
    assert(res.expected_monthly_cost >= 4'000.0);
    assert(res.monthly_budget_after_living_costs > 0.0);

    std::cout << "[OK] Test: Obelånat köp och budget efter levnadskostnader hanteras.\n";
}

void test_borrower_tax_split() {
    Motor motor;

    // 2 medlåntagare med totalt 70 000 kr/mån (35 000 kr var)
    Input in;
    in.price = 3'000'000.0;
    in.down_payment = 450'000.0;
    in.monthly_fee = 4'500.0;
    in.monthly_gross_income = 70'000.0;
    in.borrowers = 2;
    in.adults_in_household = 2;
    in.apartment_sqm = 70.0;
    in.association_debt_per_sqm = 5'000.0;

    const Decision res = motor.evaluate(in);

    assert(res.probability_within_budget > 90.0);
    assert(res.risk == RiskLevel::Low || res.risk == RiskLevel::Medium);
    assert(res.monthly_budget_after_living_costs > res.expected_monthly_cost);

    std::cout << "[OK] Test: Skattefördelning för medlåntagare fungerar.\n";
}

void test_tax_breakpoint_crossing() {
    Motor motor;

    // Inkomst över brytpunkt under 66 år (660 400 kr/år = 55 033,33 kr/mån)
    Input in;
    in.price = 2'500'000.0;
    in.down_payment = 500'000.0;
    in.monthly_fee = 3'500.0;
    in.monthly_gross_income = 65'000.0;
    in.borrowers = 1;
    in.adults_in_household = 1;
    in.apartment_sqm = 55.0;
    in.association_debt_per_sqm = 2'000.0;

    const Decision res = motor.evaluate(in);

    assert(res.risk == RiskLevel::Low);
    assert(res.probability_within_budget > 80.0);
    assert(res.monthly_budget_after_living_costs > 0.0);

    std::cout << "[OK] Test: Statlig skatt och brytpunkt hanteras.\n";
}

void test_ltv_amortization_tiers() {
    Motor motor;

    // Hög LTV (> 70 %): Pris 2M, insats 300k -> lån 1,7M -> LTV 85 % (2 % amortering)
    Input in_high;
    in_high.price = 2'000'000.0;
    in_high.down_payment = 300'000.0;
    in_high.monthly_fee = 3'000.0;
    in_high.monthly_gross_income = 45'000.0;
    in_high.apartment_sqm = 50.0;
    const Decision res_high = motor.evaluate(in_high);

    // Mellan-LTV (50–70 %): Pris 2M, insats 800k -> lån 1,2M -> LTV 60 % (1 % amortering)
    Input in_mid = in_high;
    in_mid.down_payment = 800'000.0;
    const Decision res_mid = motor.evaluate(in_mid);

    // Låg LTV (<= 50 %): Pris 2M, insats 1,2M -> lån 800k -> LTV 40 % (0 % amortering)
    Input in_low = in_high;
    in_low.down_payment = 1'200'000.0;
    const Decision res_low = motor.evaluate(in_low);

    assert(res_high.expected_monthly_cost > res_mid.expected_monthly_cost);
    assert(res_mid.expected_monthly_cost > res_low.expected_monthly_cost);

    std::cout << "[OK] Test: LTV- och amorteringsintervall (85 %, 60 %, 40 %) validerade.\n";
}

void test_intermediate_risk_levels() {
    Motor motor;

    Input in_medium;
    in_medium.price = 3'500'000.0;
    in_medium.down_payment = 750'000.0;
    in_medium.monthly_fee = 5'000.0;
    in_medium.monthly_gross_income = 38'000.0;
    in_medium.borrowers = 1;
    in_medium.adults_in_household = 1;
    in_medium.apartment_sqm = 65.0;
    in_medium.association_debt_per_sqm = 4'000.0;

    const Decision res_medium = motor.evaluate(in_medium);
    if (!(res_medium.risk == RiskLevel::Medium || res_medium.risk == RiskLevel::High)) {
        std::cerr << "Oväntad risknivå (" << static_cast<int>(res_medium.risk)
                  << ") | prob=" << res_medium.probability_within_budget
                  << "% | margin=" << res_medium.budget_margin_ratio
                  << " | budget=" << res_medium.monthly_budget_after_living_costs
                  << " | expected=" << res_medium.expected_monthly_cost << "\n";
    }
    assert(res_medium.risk == RiskLevel::Medium || res_medium.risk == RiskLevel::High);

    std::cout << "[OK] Test: Mellannivåer för risk (Medium/High) ska fungera som förväntat.\n";
}

void test_high_risk_scenario() {
    Motor motor;

    Input in;
    in.price = 5'000'000.0;
    in.down_payment = 750'000.0;
    in.monthly_fee = 8'000.0;
    in.monthly_gross_income = 30'000.0;
    in.borrowers = 1;
    in.adults_in_household = 1;
    in.apartment_sqm = 60.0;
    in.association_debt_per_sqm = 20'000.0;
    in.is_tomtratt = true;

    const Decision res = motor.evaluate(in);

    assert(res.risk == RiskLevel::Critical);
    assert(res.probability_within_budget < 40.0);
    assert(res.monthly_budget_after_living_costs < res.p95_monthly_cost);

    std::cout << "[OK] Test: Högrisk och stresseffekter fångas upp.\n";
}

void test_edge_cases() {
    Motor motor;

    // Edge case 1: Ogiltig boarea (0 m²)
    Input in_zero_sqm;
    in_zero_sqm.price = 2'000'000.0;
    in_zero_sqm.down_payment = 300'000.0;
    in_zero_sqm.monthly_fee = 3'000.0;
    in_zero_sqm.monthly_gross_income = 40'000.0;
    in_zero_sqm.apartment_sqm = 0.0;

    const Decision res1 = motor.evaluate(in_zero_sqm);
    assert(res1.risk == RiskLevel::Critical);
    assert(!res1.validation_error.empty());
    assert(approx_equal(res1.expected_monthly_cost, 0.0));

    // Edge case 2: Hög inkomst i förhållande till lån
    Input in_high_income;
    in_high_income.price = 1'500'000.0;
    in_high_income.down_payment = 500'000.0;
    in_high_income.monthly_fee = 2'500.0;
    in_high_income.monthly_gross_income = 120'000.0;
    in_high_income.apartment_sqm = 45.0;

    const Decision res2 = motor.evaluate(in_high_income);
    assert(res2.risk == RiskLevel::Low);
    assert(res2.probability_within_budget > 99.0);
    assert(res2.monthly_budget_after_living_costs > res2.p95_monthly_cost);

    std::cout << "[OK] Test: Edge cases (0 m² area, hög inkomst) verifierade.\n";
}

int main() {
    std::cout << "--- Unittest för Köpblick ---\n\n";

    try {
        test_validation();
        test_zero_loan();
        test_borrower_tax_split();
        test_tax_breakpoint_crossing();
        test_ltv_amortization_tiers();
        test_intermediate_risk_levels();
        test_high_risk_scenario();
        test_edge_cases();

        std::cout << "\n>>> ALLA TESTOMRÅDEN PASSARERADES UTAN FEL! <<<\n";
    } catch (const std::exception& e) {
        std::cerr << "\n[FEL] Ett test misslyckades med undantag: " << e.what() << "\n";
        return 1;
    }

    return 0;
}