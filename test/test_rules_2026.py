import json
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
RULES_PATH = ROOT / "rules" / "se-2026.json"


def _load_rules() -> dict:
    return json.loads(RULES_PATH.read_text(encoding="utf-8"))


def test_rules_2026_structure_and_metadata():
    data = _load_rules()
    assert data["id"] == "se-2026"
    assert data["country"] == "SE"
    assert str(data["effective_from"]).startswith("2026")
    for section in ("statutory_rules", "implementation_status", "model_defaults"):
        assert section in data, f"Saknar sektion: {section}"


def test_rules_2026_value_bounds():
    data = _load_rules()
    stat = data["statutory_rules"]
    defaults = data["model_defaults"]

    assert 0.0 < stat["bolånetak_forvarv"]["value"] <= 1.0
    assert 0.0 < stat["bolånetak_utökning"]["value"] <= 1.0
    assert 0.0 <= stat["minsta_kontantinsats"]["value"] < 0.5
    assert stat["omvärdering"]["minimum_interval_years"] >= 1

    skatt = stat["skatt_2026"]
    assert skatt["prisbasbelopp"]["value"] > 0
    assert skatt["statlig_skatt"]["brytpunkt_under_66_yearly"] > 0
    assert skatt["statlig_skatt"]["brytpunkt_over_66_yearly"] >= skatt["statlig_skatt"]["brytpunkt_under_66_yearly"]

    assert 0.15 < defaults["kommunalskatt"] < 0.50
    assert 0.0 < defaults["default_drift_ratio"] < 1.0
    assert defaults["kalp_adult_base"] > 0
    assert defaults["kalp_child"] > 0
    assert 0 < defaults["simulations"] <= defaults["max_simulations"]


def test_config_matches_rules_2026():
    core = pytest.importorskip("koapblick_core")
    data = _load_rules()
    cfg = core.Config()
    stat = data["statutory_rules"]
    defaults = data["model_defaults"]

    skatt = stat["skatt_2026"]
    rante = stat["ränteavdrag_2026"]
    underskott = rante["underskott_av_kapital"]

    assert cfg.prisbasbelopp == pytest.approx(skatt["prisbasbelopp"]["value"])
    assert cfg.statlig_skatt == pytest.approx(skatt["statlig_skatt"]["rate"])
    assert cfg.brytpunkt_under_66 == pytest.approx(skatt["statlig_skatt"]["brytpunkt_under_66_yearly"])
    assert cfg.brytpunkt_over_66 == pytest.approx(skatt["statlig_skatt"]["brytpunkt_over_66_yearly"])

    assert cfg.ranteavdrag_low == pytest.approx(underskott["rate_up_to_threshold"])
    assert cfg.ranteavdrag_high == pytest.approx(underskott["rate_above_threshold"])
    assert cfg.ranteavdrag_threshold == pytest.approx(underskott["threshold_per_person_yearly"])

    assert cfg.default_drift_ratio == pytest.approx(defaults["default_drift_ratio"])
    assert cfg.simulations == defaults["simulations"]
    assert cfg.max_simulations == defaults["max_simulations"]

    assert cfg.default_loan_renewal_rate == pytest.approx(defaults["default_loan_renewal_rate"])
    assert cfg.renovation_cost_per_sqm_at_full_risk == pytest.approx(defaults["renovation_cost_per_sqm_at_full_risk"])
    assert cfg.commercial_revenue_risk_reduction == pytest.approx(defaults["commercial_revenue_risk_reduction"])
    assert cfg.rental_apartment_risk_reduction == pytest.approx(defaults["rental_apartment_risk_reduction"])
    assert cfg.parallel_threshold == defaults["parallel_threshold"]
    assert cfg.rate_shock_mean_add == pytest.approx(defaults["rate_shock_mean_add"])
    assert cfg.rate_shock_std == pytest.approx(defaults["rate_shock_std"])
    assert cfg.tomtratt_stress_factor == pytest.approx(defaults["tomtratt_stress_factor"])
    assert cfg.tomtratt_normal_factor == pytest.approx(defaults["tomtratt_normal_factor"])
