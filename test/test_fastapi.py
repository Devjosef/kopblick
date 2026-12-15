import pytest
import sys
import os
from pathlib import Path

# 1. Sätt arbetsmappen till projektets rot (där main.py ligger)
TEST_DIR = Path(__file__).resolve().parent
ROOT_DIR = TEST_DIR.parent
os.chdir(ROOT_DIR)

# 2. Lägg till roterande mappar i sys.path
sys.path.insert(0, str(ROOT_DIR))

from fastapi.testclient import TestClient
from fastapi.responses import HTMLResponse
import main
from main import app

client = TestClient(app)

def test_fastapi_json_api():
    # Payload för JSON API-endpointen
    json_payload = {
        "price": 3000000.0,
        "down_payment": 450000.0,
        "monthly_fee": 4000.0,
        "monthly_gross_income": 50000.0,
        "current_interest": 0.035,
        "borrowers": 1,
        "adults_in_household": 1,
        "children_in_household": 0,
        "association_debt_per_sqm": 5000.0,
        "apartment_sqm": 60.0,
        "is_tomtratt": False,
        "has_commercial_revenue": False,
        "has_rental_apartments": False
    }

    response = client.post("/api/v1/evaluate", json=json_payload)
    assert response.status_code == 200, f"Förväntade 200 OK, fick {response.status_code}"
    
    data = response.json()
    assert "max_safe_budget" in data, "max_safe_budget saknas i API-responsen!"
    assert data["max_safe_budget"] > 0
    print("[OK] JSON API /api/v1/evaluate endpoint fungerar och returnerar max_safe_budget!")

def test_json_api_rejects_interest_above_supported_range():
    response = client.post(
        "/api/v1/evaluate",
        json={
            "price": 3_000_000,
            "down_payment": 450_000,
            "monthly_fee": 4_000,
            "monthly_gross_income": 50_000,
            "current_interest": 0.2501,
            "borrowers": 1,
            "adults_in_household": 1,
            "children_in_household": 0,
            "association_debt_per_sqm": 5_000,
            "apartment_sqm": 60,
        },
    )

    assert response.status_code == 422

def test_json_api_interest_fraction_reaches_engine_without_rounding(monkeypatch):
    observed_rates = []
    real_motor = main.motor

    class CapturingMotor:
        def evaluate(self, inp):
            observed_rates.append(inp.current_interest)
            return real_motor.evaluate(inp)

    monkeypatch.setattr(main, "motor", CapturingMotor())
    response = client.post(
        "/api/v1/evaluate",
        json={
            "price": 3_000_000,
            "down_payment": 450_000,
            "monthly_fee": 4_000,
            "monthly_gross_income": 50_000,
            "current_interest": 0.0375,
            "borrowers": 1,
            "adults_in_household": 1,
            "children_in_household": 0,
            "association_debt_per_sqm": 5_000,
            "apartment_sqm": 60,
        },
    )

    assert response.status_code == 200
    assert observed_rates == [0.0375]

def test_pdf_form_preserves_fractional_interest_without_rescaling(monkeypatch):
    observed_rates = []

    def capture_request(req):
        observed_rates.append(req.current_interest)
        return HTMLResponse("ok")

    monkeypatch.setattr(main, "_generate_pdf_from_request", capture_request)
    response = client.post(
        "/api/v1/report/pdf",
        data={
            "price": 3_000_000,
            "down_payment": 450_000,
            "monthly_fee": 4_000,
            "monthly_gross_income": 50_000,
            "current_interest_fraction": 0.0375,
            "borrowers": 1,
            "adults_in_household": 1,
            "children_in_household": 0,
            "association_debt_per_sqm": 5_000,
            "apartment_sqm": 60,
        },
    )

    assert response.status_code == 200
    assert observed_rates == [0.0375]

if __name__ == "__main__":
    test_fastapi_evaluate_htmx()
    test_fastapi_json_api()