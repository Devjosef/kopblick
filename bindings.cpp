#include <pybind11/pybind11.h>
#include <pybind11/stl.h>
#include "algoritm.cpp"

namespace py = pybind11;
using namespace kopblick;

PYBIND11_MODULE(koapblick_core, m) {
    m.doc() = "C++ Monte Carlo Engine för Köpblick";

    py::enum_<RiskLevel>(m, "RiskLevel")
        .value("Low", RiskLevel::Low)
        .value("Medium", RiskLevel::Medium)
        .value("High", RiskLevel::High)
        .value("Critical", RiskLevel::Critical)
        .export_values();

    py::class_<Input>(m, "Input")
        .def(py::init<>())
        .def_readwrite("price", &Input::price)
        .def_readwrite("down_payment", &Input::down_payment)
        .def_readwrite("monthly_fee", &Input::monthly_fee)
        .def_readwrite("monthly_gross_income", &Input::monthly_gross_income)
        .def_readwrite("current_interest", &Input::current_interest)
        .def_readwrite("borrowers", &Input::borrowers)
        .def_readwrite("adults_in_household", &Input::adults_in_household)
        .def_readwrite("children_in_household", &Input::children_in_household)
        .def_readwrite("association_debt_per_sqm", &Input::association_debt_per_sqm)
        .def_readwrite("apartment_sqm", &Input::apartment_sqm)
        .def_readwrite("exact_drift_ratio", &Input::exact_drift_ratio)
        .def_readwrite("exact_loan_renewal_rate", &Input::exact_loan_renewal_rate)
        .def_readwrite("is_tomtratt", &Input::is_tomtratt)
        .def_readwrite("renovation_risk_factor", &Input::renovation_risk_factor)
        .def_readwrite("has_commercial_revenue", &Input::has_commercial_revenue)
        .def_readwrite("has_rental_apartments", &Input::has_rental_apartments)
        .def_readwrite("municipal_tax_rate", &Input::municipal_tax_rate)
        .def_readwrite("capital_income_per_person_yearly", &Input::capital_income_per_person_yearly)
        .def_readwrite("borrowers_over_66", &Input::borrowers_over_66)
        .def_readwrite("newly_produced_first_acquirer", &Input::newly_produced_first_acquirer)
        .def_readwrite("amortization_exemption_approved", &Input::amortization_exemption_approved)
        .def_readwrite("years_since_purchase", &Input::years_since_purchase)
        .def_readwrite("property_value_for_ltv", &Input::property_value_for_ltv);

    py::class_<Decision>(m, "Decision")
        .def(py::init<>())
        .def_readonly("verdict", &Decision::verdict)
        .def_readonly("risk", &Decision::risk)
        .def_readonly("expected_monthly_cost", &Decision::expected_monthly_cost)
        .def_readonly("p95_monthly_cost", &Decision::p95_monthly_cost)
        .def_readonly("probability_within_budget", &Decision::probability_within_budget)
        .def_readonly("stress_scenario_monthly_cost", &Decision::stress_scenario_monthly_cost)
        .def_readonly("budget_margin_ratio", &Decision::budget_margin_ratio)
        .def_readonly("monthly_budget_after_living_costs", &Decision::monthly_budget_after_living_costs)
        .def_readonly("risk_reason", &Decision::risk_reason)
        .def_readonly("main_driver", &Decision::main_driver)
        .def_readonly("validation_error", &Decision::validation_error)
        .def_readonly("recommended_actions", &Decision::recommended_actions);

    py::class_<Config>(m, "Config")
        .def(py::init<>())
        .def_readwrite("prisbasbelopp", &Config::prisbasbelopp)
        .def_readwrite("brytpunkt_under_66", &Config::brytpunkt_under_66)
        .def_readwrite("brytpunkt_over_66", &Config::brytpunkt_over_66)
        .def_readwrite("statlig_skatt", &Config::statlig_skatt)
        .def_readwrite("ranteavdrag_low", &Config::ranteavdrag_low)
        .def_readwrite("ranteavdrag_high", &Config::ranteavdrag_high)
        .def_readwrite("ranteavdrag_threshold", &Config::ranteavdrag_threshold)
        .def_readwrite("capital_income_tax_rate", &Config::capital_income_tax_rate)
        .def_readwrite("max_ltv", &Config::max_ltv)
        .def_readwrite("amortization_rate_above_70", &Config::amortization_rate_above_70)
        .def_readwrite("amortization_rate_50_to_70", &Config::amortization_rate_50_to_70)
        .def_readwrite("amortization_rate_at_or_below_50", &Config::amortization_rate_at_or_below_50)
        .def_readwrite("new_production_exemption_max_years", &Config::new_production_exemption_max_years)
        .def_readwrite("default_drift_ratio", &Config::default_drift_ratio)
        .def_readwrite("default_loan_renewal_rate", &Config::default_loan_renewal_rate)
        .def_readwrite("renovation_cost_per_sqm_at_full_risk", &Config::renovation_cost_per_sqm_at_full_risk)
        .def_readwrite("commercial_revenue_risk_reduction", &Config::commercial_revenue_risk_reduction)
        .def_readwrite("rental_apartment_risk_reduction", &Config::rental_apartment_risk_reduction)
        .def_readwrite("living_cost_first_adult", &Config::living_cost_first_adult)
        .def_readwrite("living_cost_additional_adult", &Config::living_cost_additional_adult)
        .def_readwrite("living_cost_child", &Config::living_cost_child)
        .def_readwrite("simulations", &Config::simulations)
        .def_readwrite("max_simulations", &Config::max_simulations)
        .def_readwrite("parallel_threshold", &Config::parallel_threshold)
        .def_readwrite("rate_shock_mean_add", &Config::rate_shock_mean_add)
        .def_readwrite("rate_shock_std", &Config::rate_shock_std)
        .def_readwrite("fee_inflation_min", &Config::fee_inflation_min)
        .def_readwrite("fee_inflation_max", &Config::fee_inflation_max)
        .def_readwrite("stress_rate_absolute_add", &Config::stress_rate_absolute_add)
        .def_readwrite("stress_rate_floor", &Config::stress_rate_floor)
        .def_readwrite("tomtratt_stress_factor", &Config::tomtratt_stress_factor)
        .def_readwrite("tomtratt_normal_factor", &Config::tomtratt_normal_factor);

    py::class_<Motor>(m, "Motor")
        .def(py::init<>())
        .def_readwrite("config", &Motor::config)
        .def("evaluate", &Motor::evaluate, "Utför Monte Carlo-simuleringen och returnerar ett Decision-objekt");
}