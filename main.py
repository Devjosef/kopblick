from collections import defaultdict, deque
from contextlib import asynccontextmanager
import os
from pathlib import Path
import sys
import time
from typing import List, Optional

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
import numpy as np
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent
BUILD_DIR = BASE_DIR / "build"

so_files = list(BUILD_DIR.rglob("koapblick_core*.so"))
if so_files:
    sys.path.append(str(so_files[0].parent))
else:
    sys.path.append(str(BUILD_DIR))

import chart_engine
from database import (
    schedule_analytics_cleanup,
    shutdown_analytics_writer,
)
import koapblick_core
import pdf_engine
from risk_rules import RiskAnalysisRules


RATE_LIMIT_WINDOW_SEC = 60
RATE_LIMIT_MAX_REQUESTS = 30
_request_log: dict[str, deque[float]] = defaultdict(deque)


def check_rate_limit(request: Request) -> None:
    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    q = _request_log[client_ip]
    while q and now - q[0] > RATE_LIMIT_WINDOW_SEC:
        q.popleft()
    if len(q) >= RATE_LIMIT_MAX_REQUESTS:
        raise HTTPException(status_code=429, detail="Too many requests")
    q.append(now)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    schedule_analytics_cleanup()
    try:
        yield
    finally:
        shutdown_analytics_writer()


app = FastAPI(
    title="Köpblick API",
    description="Blixtsnabb C++-driven Monte Carlo-riskanalys och PDF-rapport för bostadsrättsköp.",
    version="2.0.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

DEFAULT_CURRENT_INTEREST = 0.035
MAX_CURRENT_INTEREST = 0.25


class EvaluationRequest(BaseModel):
    price: float = Field(..., gt=0, description="Köpris i kr")
    down_payment: float = Field(..., ge=0, description="Kontantinsats i kr")
    monthly_fee: float = Field(..., ge=0, description="Månadsavgift till föreningen i kr")
    monthly_gross_income: float = Field(..., gt=0, description="Hushållets bruttoinkomst/mån i kr")
    current_interest: float = Field(
        DEFAULT_CURRENT_INTEREST,
        ge=0.0,
        le=MAX_CURRENT_INTEREST,
        allow_inf_nan=False,
        description="Årsränta som andel (t.ex. 0.035 för 3.5%)",
    )
    borrowers: int = Field(1, ge=1, description="Antal medlåntagare")
    adults_in_household: int = Field(1, ge=1, description="Antal vuxna i hushållet")
    children_in_household: int = Field(0, ge=0, description="Antal barn i hushållet")
    association_debt_per_sqm: float = Field(0.0, ge=0, description="Föreningens skuld i kr/m². Använder schablon om 0.0.")
    apartment_sqm: float = Field(..., gt=0, description="Lägenhetens boarea i m²")
    building_year: Optional[int] = Field(None, description="Fastighetens byggår")
    exact_drift_ratio: Optional[float] = Field(None, description="Exakt driftandel (0-1)")
    exact_loan_renewal_rate: Optional[float] = Field(None, description="Exakt låneförnyelseandel (0-1)")
    is_tomtratt: bool = Field(False, description="Om föreningen har tomträtt")
    renovation_risk_factor: float = Field(0.0, ge=0.0, le=1.0, description="Manuell renoveringsrisk (0.0 - 1.0). Räknas annars ut från byggår.")
    has_commercial_revenue: bool = Field(False, description="Har kommersiella lokaler")
    has_rental_apartments: bool = Field(False, description="Har hyresrätter som tillgång")
    municipal_tax_rate: float = Field(0.3238, ge=0.0, le=0.60, description="Kommunalskattesats som andel")
    capital_income_per_person_yearly: float = Field(0.0, ge=0.0, description="Kapitalinkomst per låntagare och år i kr")
    borrowers_over_66: int = Field(0, ge=0, description="Antal låntagare över 66 år")
    newly_produced_first_acquirer: bool = Field(False, description="Förstahandsköpare av nyproduktion")
    amortization_exemption_approved: bool = Field(False, description="Godkänt amorteringsundantag")
    years_since_purchase: int = Field(0, ge=0, le=100, description="Antal år sedan köpet")
    property_value_for_ltv: Optional[float] = Field(None, gt=0, description="Omvärderat bostadsvärde för beräkning av belåningsgrad")


class EvaluationResponse(BaseModel):
    verdict: str
    risk_level: str
    monthly_cost_base: float
    p95_cost: float
    probability_safe: float
    max_possible_cost: float
    necessity_degree: float
    max_safe_budget: float
    risk_reason: str
    main_driver: str
    recommended_actions: List[str]


motor = koapblick_core.Motor()


def _get_renovation_risk(req: EvaluationRequest) -> float:
    if req.renovation_risk_factor > 0.0:
        return req.renovation_risk_factor
    return RiskAnalysisRules.calculate_renovation_risk(req.building_year)


def _get_association_debt(req: EvaluationRequest) -> float:
    if req.association_debt_per_sqm > 0.0:
        return req.association_debt_per_sqm
    return RiskAnalysisRules.estimate_default_debt_per_sqm(req.building_year)


def _interest_from_percent(interest_percent: float) -> float:
    return interest_percent / 100.0


def _map_request_to_cpp_input(req: EvaluationRequest) -> koapblick_core.Input:
    inp = koapblick_core.Input()
    inp.price = req.price
    inp.down_payment = req.down_payment
    inp.monthly_fee = req.monthly_fee
    inp.monthly_gross_income = req.monthly_gross_income
    inp.current_interest = req.current_interest
    inp.borrowers = req.borrowers
    inp.adults_in_household = req.adults_in_household
    inp.children_in_household = req.children_in_household
    inp.association_debt_per_sqm = _get_association_debt(req)
    inp.apartment_sqm = req.apartment_sqm
    inp.is_tomtratt = req.is_tomtratt
    inp.renovation_risk_factor = _get_renovation_risk(req)
    inp.has_commercial_revenue = req.has_commercial_revenue
    inp.has_rental_apartments = req.has_rental_apartments
    inp.municipal_tax_rate = req.municipal_tax_rate
    inp.capital_income_per_person_yearly = req.capital_income_per_person_yearly
    inp.borrowers_over_66 = req.borrowers_over_66
    inp.newly_produced_first_acquirer = req.newly_produced_first_acquirer
    inp.amortization_exemption_approved = req.amortization_exemption_approved
    inp.years_since_purchase = req.years_since_purchase

    if req.exact_drift_ratio is not None:
        inp.exact_drift_ratio = req.exact_drift_ratio
    if req.exact_loan_renewal_rate is not None:
        inp.exact_loan_renewal_rate = req.exact_loan_renewal_rate
    if req.property_value_for_ltv is not None:
        inp.property_value_for_ltv = req.property_value_for_ltv

    return inp


def _generate_pdf_from_request(req: EvaluationRequest):
    inp = _map_request_to_cpp_input(req)
    res = motor.evaluate(inp)

    if res.validation_error:
        raise HTTPException(status_code=400, detail=res.validation_error)

    effective_debt = inp.association_debt_per_sqm
    questions = RiskAnalysisRules.generate_buyer_questions(
        req.building_year, req.is_tomtratt, req.has_commercial_revenue, effective_debt
    )
    combined_actions = list(res.recommended_actions) + questions

    std_dev = max((res.p95_monthly_cost - res.expected_monthly_cost) / 1.645, 100.0)
    simulated_data = np.random.normal(res.expected_monthly_cost, std_dev, 10000)

    chart_buf = chart_engine.generate_cost_distribution_chart(
        simulated_costs=simulated_data,
        avg_cost=res.expected_monthly_cost,
        p95_cost=res.p95_monthly_cost
    )

    pdf_buf = pdf_engine.generate_pdf_report(
        verdict=res.verdict,
        risk_level=str(res.risk).replace("RiskLevel.", ""),
        monthly_cost_base=res.expected_monthly_cost,
        p95_cost=res.p95_monthly_cost,
        probability_safe=res.probability_within_budget,
        max_possible_cost=res.stress_scenario_monthly_cost,
        necessity_degree=res.budget_margin_ratio,
        risk_reason=res.risk_reason,
        main_driver=res.main_driver,
        recommended_actions=combined_actions,
        chart_buf=chart_buf
    )

    return StreamingResponse(
        pdf_buf,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=kopblick_analys.pdf"}
    )


STATIC_INDEX = BASE_DIR / "static" / "index.html"


@app.get("/", include_in_schema=False)
def read_root():
    return FileResponse(STATIC_INDEX, media_type="text/html")


@app.get("/faq", include_in_schema=False)
@app.get("/about", include_in_schema=False)
def read_dialog_direct():
    return FileResponse(STATIC_INDEX, media_type="text/html")


@app.post(
    "/api/v1/evaluate",
    response_model=EvaluationResponse,
    dependencies=[Depends(check_rate_limit)],
)
def evaluate_property(req: EvaluationRequest):
    inp = _map_request_to_cpp_input(req)
    res = motor.evaluate(inp)

    if res.validation_error:
        raise HTTPException(status_code=400, detail=res.validation_error)

    effective_debt = inp.association_debt_per_sqm
    questions = RiskAnalysisRules.generate_buyer_questions(
        req.building_year, req.is_tomtratt, req.has_commercial_revenue, effective_debt
    )
    combined_actions = list(res.recommended_actions) + questions

    return EvaluationResponse(
        verdict=res.verdict,
        risk_level=str(res.risk).replace("RiskLevel.", ""),
        monthly_cost_base=round(res.expected_monthly_cost, 2),
        p95_cost=round(res.p95_monthly_cost, 2),
        probability_safe=round(res.probability_within_budget, 1),
        max_possible_cost=round(res.stress_scenario_monthly_cost, 2),
        necessity_degree=round(res.budget_margin_ratio, 2),
        max_safe_budget=round(res.monthly_budget_after_living_costs, 2),
        risk_reason=res.risk_reason,
        main_driver=res.main_driver,
        recommended_actions=combined_actions
    )


@app.post(
    "/api/v1/report/pdf",
    dependencies=[Depends(check_rate_limit)],
)
def generate_pdf_endpoint(
    price: Optional[float] = Form(None),
    down_payment: Optional[float] = Form(None),
    monthly_fee: Optional[float] = Form(None),
    monthly_gross_income: Optional[float] = Form(None),
    current_interest: Optional[float] = Form(None),
    current_interest_fraction: Optional[float] = Form(None),
    borrowers: Optional[int] = Form(None),
    adults_in_household: Optional[int] = Form(None),
    children_in_household: Optional[int] = Form(None),
    apartment_sqm: Optional[float] = Form(None),
    building_year: Optional[int] = Form(None),
    association_debt_per_sqm: Optional[float] = Form(None),
    is_tomtratt: Optional[bool] = Form(None),
    has_commercial_revenue: Optional[bool] = Form(None),
    has_rental_apartments: Optional[bool] = Form(None),
    json_req: Optional[EvaluationRequest] = None
):
    if price is not None:
        if current_interest is not None and current_interest_fraction is not None:
            raise HTTPException(
                status_code=422,
                detail="Ange räntan antingen i procent eller som andel, inte båda.",
            )
        if current_interest_fraction is not None:
            interest_fraction = current_interest_fraction
        elif current_interest is not None:
            interest_fraction = _interest_from_percent(current_interest)
        else:
            interest_fraction = DEFAULT_CURRENT_INTEREST

        req = EvaluationRequest(
            price=price,
            down_payment=down_payment or 0.0,
            monthly_fee=monthly_fee or 0.0,
            monthly_gross_income=monthly_gross_income or 1.0,
            current_interest=interest_fraction,
            borrowers=borrowers or 1,
            adults_in_household=adults_in_household or 1,
            children_in_household=children_in_household or 0,
            apartment_sqm=apartment_sqm or 1.0,
            building_year=building_year,
            association_debt_per_sqm=association_debt_per_sqm or 0.0,
            is_tomtratt=is_tomtratt or False,
            has_commercial_revenue=has_commercial_revenue or False,
            has_rental_apartments=has_rental_apartments or False
        )
    elif json_req is not None:
        req = json_req
    else:
        raise HTTPException(status_code=400, detail="Saknar data för PDF-generering.")

    return _generate_pdf_from_request(req)
