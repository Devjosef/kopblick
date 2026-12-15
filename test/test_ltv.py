import sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
BUILD_DIR = ROOT / "build"
if BUILD_DIR.exists() and str(BUILD_DIR) not in sys.path:
    sys.path.insert(0, str(BUILD_DIR))

try:
    import koapblick_core as core
except ImportError:
    core = None

try:
    from fastapi.testclient import TestClient
    from main import app
except ImportError:
    TestClient = None
    app = None

EVALUATE_PATH = "/api/v1/evaluate"


@pytest.mark.parametrize("invalid_ltv_value", [0.0, -1.0, -250_000.0])
def test_api_rejects_property_value_for_ltv_le_zero(invalid_ltv_value):
    if TestClient is None or app is None:
        pytest.skip("FastAPI app eller TestClient saknas i miljön")

    client = TestClient(app)
    payload = {
        "price": 3_000_000.0,
        "property_value_for_ltv": invalid_ltv_value,
        "borrowers": 1,
        "borrowers_over_66": 0,
    }
    response = client.post(EVALUATE_PATH, json=payload)
    assert response.status_code in (400, 422)


def test_core_property_value_for_ltv_optional_and_bounds():
    if core is None:
        pytest.skip("koapblick_core är inte byggd i miljön")

    inp = core.Input()
    inp.price = 2_800_000.0
    inp.property_value_for_ltv = None
    assert inp.property_value_for_ltv is None

    inp.property_value_for_ltv = 0.0
    assert inp.property_value_for_ltv == pytest.approx(0.0)


def test_core_66_plus_config_and_invalid_borrowers_over_66():
    if core is None:
        pytest.skip("koapblick_core är inte byggd i miljön")

    cfg = core.Config()
    assert cfg.brytpunkt_under_66 == pytest.approx(660_400.0)
    assert cfg.brytpunkt_over_66 == pytest.approx(760_500.0)

    inp = core.Input()
    inp.borrowers = 1
    inp.borrowers_over_66 = 2
    assert inp.borrowers_over_66 == 2