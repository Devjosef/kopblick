import sqlite3

import pytest
from fastapi.testclient import TestClient

import database
import main
from data_validation import BOUNDARIES, validate_data


@pytest.mark.parametrize(
    ("field", "invalid_value"),
    [
        (field, value)
        for field, (minimum, maximum) in BOUNDARIES.items()
        for value in (minimum - 1, maximum + 1)
    ],
)
def test_spam_rejection_outside_boundary(field, invalid_value):
    assert validate_data({field: invalid_value}) is False


def test_cleanup_rolls_up_expired_and_removes_invalid_rows_once_per_month(
    monkeypatch, tmp_path
):
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "analytics.db")
    database.initialize_database()
    with sqlite3.connect(database.DATABASE_PATH) as connection:
        connection.execute(
            """
            INSERT INTO analytics_events (
                timestamp, price, down_payment, monthly_fee,
                monthly_gross_income, current_interest, apartment_sqm,
                building_year, association_debt_per_sqm, is_tomtratt,
                has_commercial_revenue, has_rental_apartments, risk_level,
                monthly_cost_base, p95_cost, probability_safe,
                max_possible_cost, necessity_degree
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "2020-01-01T00:00:00Z", 3_000_000, 450_000, 4_000,
                50_000, 0.035, 60, 1990, 5_000, 0, 0, 0,
                "Medium", 15_000, 18_000, 95, 22_000, 0.4,
            ),
        )
        connection.execute(
            """
            INSERT INTO analytics_events (
                timestamp, price, down_payment, monthly_fee,
                monthly_gross_income, current_interest, apartment_sqm,
                building_year, association_debt_per_sqm, is_tomtratt,
                has_commercial_revenue, has_rental_apartments, risk_level,
                monthly_cost_base, p95_cost, probability_safe,
                max_possible_cost, necessity_degree
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "2026-10-08T06:00:00Z", 100, 450_000, 4_000,
                50_000, 0.035, 60, 1990, 5_000, 0, 0, 0,
                "Medium", 15_000, 18_000, 95, 22_000, 0.4,
            ),
        )
        connection.execute(
            """
            INSERT INTO analytics_events (
                timestamp, price, down_payment, monthly_fee,
                monthly_gross_income, current_interest, apartment_sqm,
                building_year, association_debt_per_sqm, is_tomtratt,
                has_commercial_revenue, has_rental_apartments, risk_level,
                monthly_cost_base, p95_cost, probability_safe,
                max_possible_cost, necessity_degree
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "2026-10-08T06:00:00Z", 3_000_000, 450_000, 4_000,
                50_000, 0.035, 60, 1990, 5_000, 0, 0, 0,
                "Medium", 15_000, 18_000, 95, 22_000, 0.4,
            ),
        )

    assert database.cleanup_old_analytics() == 2
    assert database.cleanup_old_analytics() == 0
    with sqlite3.connect(database.DATABASE_PATH) as connection:
        assert connection.execute(
            "SELECT COUNT(*) FROM analytics_events"
        ).fetchone()[0] == 1
        summary = connection.execute(
            """
            SELECT year_month, risk_level, event_count
            FROM monthly_analytics_summary
            """
        ).fetchone()
        assert summary == ("2020-01", "Medium", 1)


def test_application_lifespan_schedules_and_shuts_down_analytics(monkeypatch):
    events = []
    monkeypatch.setattr(
        main, "schedule_analytics_cleanup", lambda: events.append("schedule")
    )
    monkeypatch.setattr(
        main, "shutdown_analytics_writer", lambda: events.append("shutdown")
    )
    with TestClient(main.app):
        pass
    assert events == ["schedule", "shutdown"]
