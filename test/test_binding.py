import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
BUILD_DIR = BASE_DIR.parent / "build"

so_files = list(BUILD_DIR.rglob("koapblick_core*.so"))
if so_files:
    sys.path.insert(0, str(so_files[0].parent))
else:
    sys.path.insert(0, str(BUILD_DIR))

import koapblick_core


def _build_valid_input() -> koapblick_core.Input:
    inp = koapblick_core.Input()
    inp.price = 3_500_000.0
    inp.down_payment = 700_000.0
    inp.monthly_fee = 4_500.0
    inp.monthly_gross_income = 45_000.0
    inp.apartment_sqm = 65.0
    inp.association_debt_per_sqm = 5_000.0
    return inp


def test_engine_valid_input() -> None:
    motor = koapblick_core.Motor()
    res = motor.evaluate(_build_valid_input())

    assert res.validation_error == ""
    assert res.expected_monthly_cost > 0.0
    assert res.p95_monthly_cost >= res.expected_monthly_cost
    assert 0.0 <= res.probability_within_budget <= 100.0
    assert res.risk in {
        koapblick_core.RiskLevel.Low,
        koapblick_core.RiskLevel.Medium,
        koapblick_core.RiskLevel.High,
        koapblick_core.RiskLevel.Critical,
    }


def test_engine_negative_price_rejected() -> None:
    motor = koapblick_core.Motor()
    bad_inp = _build_valid_input()
    bad_inp.price = -100_000.0

    bad_res = motor.evaluate(bad_inp)
    assert bad_res.validation_error != "", "Engine did not report validation error for negative price"
    assert bad_res.expected_monthly_cost == 0.0


if __name__ == "__main__":
    test_engine_valid_input()
    test_engine_negative_price_rejected()
    print("[OK] Python binding checks passed.")
