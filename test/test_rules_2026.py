import json
import sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
RULES_PATH = ROOT / "rules" / "se-2026.json"
BUILD_DIR = ROOT / "build"

if BUILD_DIR.exists() and str(BUILD_DIR) not in sys.path:
    sys.path.insert(0, str(BUILD_DIR))

try:
    import koapblick_core as core
except ImportError:
    core = None


def _find_key(obj, target_key):
    if isinstance(obj, dict):
        if target_key in obj:
            return obj[target_key]
        for value in obj.values():
            found = _find_key(value, target_key)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = _find_key(item, target_key)
            if found is not None:
                return found
    return None


@pytest.fixture(scope="module")
def rules_2026():
    assert RULES_PATH.exists(), f"Regelfil saknas: {RULES_PATH}"
    with RULES_PATH.open(encoding="utf-8") as f:
        data = json.load(f)
    assert isinstance(data, dict)
    return data


def test_rules_2026_metadata_and_sections(rules_2026):
    assert rules_2026["country"] == "SE"
    assert isinstance(rules_2026["id"], str) and rules_2026["id"]
    assert isinstance(rules_2026["effective_from"], str) and rules_2026["effective_from"]
    assert isinstance(rules_2026["last_verified"], str) and rules_2026["last_verified"]

    expected_statutory = {
        "bolånetak_forvarv",
        "bolånetak_utökning",
        "minsta_kontantinsats",
        "omvärdering",
        "amortering",
        "skatt_2026",
        "ränteavdrag_2026",
    }
    assert expected_statutory.issubset(rules_2026["statutory_rules"].keys())

    expected_status = {
        "bolånetak_forvarv",
        "bolånetak_utökning",
        "omvärdering",
        "amortering",
        "grundavdrag",
        "jobbskatteavdrag",
        "ränteavdrag",
        "kommunalskatt",
    }
    assert expected_status.issubset(rules_2026["implementation_status"].keys())


def test_rules_2026_tax_and_model_defaults_ranges(rules_2026):
    statlig = _find_key(rules_2026["statutory_rules"]["skatt_2026"], "statlig_skatt")
    prisbas = _find_key(rules_2026["statutory_rules"]["skatt_2026"], "prisbasbelopp")

    assert isinstance(statlig, dict)
    assert 0.0 < statlig["rate"] < 0.6
    assert statlig["brytpunkt_under_66_yearly"] > 0
    assert statlig["brytpunkt_over_66_yearly"] > statlig["brytpunkt_under_66_yearly"]

    assert isinstance(prisbas, dict)
    assert prisbas["value"] > 0

    defaults = rules_2026["model_defaults"]
    assert 0.15 < defaults["kommunalskatt"] < 0.50
    assert 0.0 <= defaults["default_drift_ratio"] <= 1.0
    assert defaults["simulations"] >= 100
    assert defaults["max_simulations"] >= defaults["simulations"]
    assert defaults["kalp_adult_base"] > 0
    assert defaults["kalp_child"] > 0


def test_rules_2026_matches_core_config(rules_2026):
    if core is None:
        pytest.skip("koapblick_core är inte byggd i miljön")

    statlig = _find_key(rules_2026["statutory_rules"]["skatt_2026"], "statlig_skatt")
    defaults = rules_2026["model_defaults"]
    cfg = core.Config()

    assert cfg.brytpunkt_under_66 == pytest.approx(statlig["brytpunkt_under_66_yearly"])
    assert cfg.brytpunkt_over_66 == pytest.approx(statlig["brytpunkt_over_66_yearly"])
    assert cfg.default_drift_ratio == pytest.approx(defaults["default_drift_ratio"])
    assert cfg.simulations == defaults["simulations"]
    assert cfg.max_simulations == defaults["max_simulations"]