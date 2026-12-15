from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timedelta, timezone
import logging
import math
import os
from pathlib import Path
import sqlite3
from typing import Any, Mapping

from data_validation import BOUNDARIES, validate_data


DATABASE_PATH = Path(__file__).resolve().parent / "analytics.db"
BUSY_TIMEOUT = 5000
logger = logging.getLogger(__name__)
_writer = ThreadPoolExecutor(max_workers=1, thread_name_prefix="analytics-writer")

_INPUT_COLUMNS = (
    "price",
    "down_payment",
    "monthly_fee",
    "monthly_gross_income",
    "current_interest",
    "apartment_sqm",
    "building_year",
    "association_debt_per_sqm",
    "is_tomtratt",
    "has_commercial_revenue",
    "has_rental_apartments",
)
_DECISION_COLUMNS = (
    "risk_level",
    "monthly_cost_base",
    "p95_cost",
    "probability_safe",
    "max_possible_cost",
    "necessity_degree",
)
_RISK_LEVELS = {"Low", "Medium", "High", "Critical"}
_BOOLEAN_COLUMNS = {
    "is_tomtratt",
    "has_commercial_revenue",
    "has_rental_apartments",
}


def _get_remote_config() -> tuple[str, str]:
    url = (
        os.getenv("ANALYTICS_DB_URL", "").strip()
        or os.getenv("TURSO_DATABASE_URL", "").strip()
    )
    token = (
        os.getenv("ANALYTICS_DB_AUTH_TOKEN", "").strip()
        or os.getenv("TURSO_AUTH_TOKEN", "").strip()
    )
    return url, token


def _open_connection() -> Any:
    remote_url, remote_token = _get_remote_config()
    if remote_url:
        try:
            import libsql  # type: ignore[import-not-found]
        except ImportError as exc:
            raise RuntimeError(
                "ANALYTICS_DB_URL is set, but the 'libsql' package is not installed."
            ) from exc
        if remote_token:
            return libsql.connect(database=remote_url, auth_token=remote_token)
        return libsql.connect(database=remote_url)

    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH, timeout=BUSY_TIMEOUT / 1000)
    connection.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT}")
    connection.execute("PRAGMA journal_mode = WAL")
    return connection


def _apply_schema(connection: Any, is_remote: bool) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS analytics_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            price REAL NOT NULL,
            down_payment REAL NOT NULL,
            monthly_fee REAL NOT NULL,
            monthly_gross_income REAL NOT NULL,
            current_interest REAL NOT NULL,
            apartment_sqm REAL NOT NULL,
            building_year INTEGER,
            association_debt_per_sqm REAL NOT NULL,
            is_tomtratt BOOLEAN NOT NULL CHECK (is_tomtratt IN (0, 1)),
            has_commercial_revenue BOOLEAN NOT NULL
                CHECK (has_commercial_revenue IN (0, 1)),
            has_rental_apartments BOOLEAN NOT NULL
                CHECK (has_rental_apartments IN (0, 1)),
            risk_level TEXT NOT NULL
                CHECK (risk_level IN ('Low', 'Medium', 'High', 'Critical')),
            monthly_cost_base REAL NOT NULL,
            p95_cost REAL NOT NULL,
            probability_safe REAL NOT NULL,
            max_possible_cost REAL NOT NULL,
            necessity_degree REAL NOT NULL
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS monthly_analytics_summary (
            year_month TEXT NOT NULL,
            risk_level TEXT NOT NULL,
            event_count INTEGER NOT NULL,
            avg_price REAL NOT NULL,
            avg_monthly_fee REAL NOT NULL,
            avg_monthly_cost_base REAL NOT NULL,
            avg_p95_cost REAL NOT NULL,
            avg_probability_safe REAL NOT NULL,
            PRIMARY KEY (year_month, risk_level)
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS analytics_maintenance (
            task TEXT PRIMARY KEY,
            last_run_month TEXT NOT NULL
        )
        """
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_analytics_timestamp "
        "ON analytics_events(timestamp)"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_analytics_risk_level "
        "ON analytics_events(risk_level)"
    )
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_analytics_building_year "
        "ON analytics_events(building_year)"
    )
    if not is_remote:
        connection.commit()


def initialize_database() -> None:
    remote_url, _ = _get_remote_config()
    with closing(_open_connection()) as connection:
        _apply_schema(connection, is_remote=bool(remote_url))


def _rollup_expired_events(connection: Any, cutoff: str) -> None:
    connection.execute(
        """
        INSERT INTO monthly_analytics_summary (
            year_month,
            risk_level,
            event_count,
            avg_price,
            avg_monthly_fee,
            avg_monthly_cost_base,
            avg_p95_cost,
            avg_probability_safe
        )
        SELECT
            substr(timestamp, 1, 7) AS year_month,
            risk_level,
            COUNT(*) AS event_count,
            AVG(price) AS avg_price,
            AVG(monthly_fee) AS avg_monthly_fee,
            AVG(monthly_cost_base) AS avg_monthly_cost_base,
            AVG(p95_cost) AS avg_p95_cost,
            AVG(probability_safe) AS avg_probability_safe
        FROM analytics_events
        WHERE timestamp < ?
        GROUP BY substr(timestamp, 1, 7), risk_level
        ON CONFLICT(year_month, risk_level) DO UPDATE SET
            avg_price = (
                (monthly_analytics_summary.avg_price * monthly_analytics_summary.event_count)
                + (excluded.avg_price * excluded.event_count)
            ) / (monthly_analytics_summary.event_count + excluded.event_count),
            avg_monthly_fee = (
                (monthly_analytics_summary.avg_monthly_fee * monthly_analytics_summary.event_count)
                + (excluded.avg_monthly_fee * excluded.event_count)
            ) / (monthly_analytics_summary.event_count + excluded.event_count),
            avg_monthly_cost_base = (
                (monthly_analytics_summary.avg_monthly_cost_base * monthly_analytics_summary.event_count)
                + (excluded.avg_monthly_cost_base * excluded.event_count)
            ) / (monthly_analytics_summary.event_count + excluded.event_count),
            avg_p95_cost = (
                (monthly_analytics_summary.avg_p95_cost * monthly_analytics_summary.event_count)
                + (excluded.avg_p95_cost * excluded.event_count)
            ) / (monthly_analytics_summary.event_count + excluded.event_count),
            avg_probability_safe = (
                (monthly_analytics_summary.avg_probability_safe * monthly_analytics_summary.event_count)
                + (excluded.avg_probability_safe * excluded.event_count)
            ) / (monthly_analytics_summary.event_count + excluded.event_count),
            event_count = monthly_analytics_summary.event_count + excluded.event_count
        """,
        (cutoff,),
    )


def cleanup_old_analytics() -> int:
    initialize_database()
    now = datetime.now(timezone.utc)
    month_key = now.strftime("%Y-%m")
    cutoff = (now - timedelta(days=90)).strftime("%Y-%m-%dT%H:%M:%SZ")
    remote_url, _ = _get_remote_config()
    is_remote = bool(remote_url)

    boundary_checks = []
    for field, (minimum, maximum) in BOUNDARIES.items():
        if field == "building_year":
            boundary_checks.append(
                "(building_year IS NOT NULL AND "
                "(typeof(building_year) != 'integer' OR "
                "building_year < ? OR building_year > ?))"
            )
        else:
            boundary_checks.append(
                f"({field} IS NULL OR typeof({field}) NOT IN ('integer', 'real') "
                f"OR {field} < ? OR {field} > ?)"
            )

    invalid_predicate = " OR ".join(boundary_checks)
    invalid_params: list[Any] = []
    for minimum, maximum in BOUNDARIES.values():
        invalid_params.extend((minimum, maximum))

    with closing(_open_connection()) as connection:
        if not is_remote:
            connection.execute("BEGIN IMMEDIATE")
        try:
            completed_month = connection.execute(
                "SELECT last_run_month FROM analytics_maintenance "
                "WHERE task = 'analytics_cleanup'"
            ).fetchone()
            if completed_month is not None and completed_month[0] == month_key:
                connection.commit()
                return 0

            _rollup_expired_events(connection, cutoff)
            expired_cursor = connection.execute(
                "DELETE FROM analytics_events WHERE timestamp < ?", (cutoff,)
            )
            invalid_cursor = connection.execute(
                f"DELETE FROM analytics_events WHERE {invalid_predicate}",
                invalid_params,
            )
            deleted_count = (expired_cursor.rowcount or 0) + (invalid_cursor.rowcount or 0)
            connection.execute(
                "INSERT INTO analytics_maintenance (task, last_run_month) "
                "VALUES ('analytics_cleanup', ?) "
                "ON CONFLICT(task) DO UPDATE SET last_run_month = excluded.last_run_month",
                (month_key,),
            )
            connection.commit()
            return deleted_count
        except Exception:
            connection.rollback()
            raise


def _run_scheduled_analytics_cleanup() -> None:
    try:
        cleanup_old_analytics()
    except Exception:
        logger.exception("Scheduled analytics cleanup failed")


def schedule_analytics_cleanup() -> None:
    try:
        _writer.submit(_run_scheduled_analytics_cleanup)
    except RuntimeError:
        logger.exception("Unable to queue scheduled analytics cleanup")


def flush_analytics_writer(timeout: float | None = None) -> None:
    done_future = _writer.submit(lambda: None)
    done_future.result(timeout=timeout)


def shutdown_analytics_writer() -> None:
    _writer.shutdown(wait=False)


def _as_finite_number(value: Any) -> bool:
    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and math.isfinite(value)
    )


def _prepare_event(
    input_data: Mapping[str, Any], decision: Mapping[str, Any]
) -> dict[str, Any] | None:
    if not validate_data(input_data):
        return None
    if any(field not in input_data for field in _INPUT_COLUMNS if field != "building_year"):
        return None
    if any(field not in decision for field in _DECISION_COLUMNS):
        return None
    if (
        not isinstance(decision["risk_level"], str)
        or decision["risk_level"] not in _RISK_LEVELS
    ):
        return None

    event: dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    }
    for field in _INPUT_COLUMNS:
        value = input_data.get(field)
        if field == "building_year" and value is None:
            event[field] = None
        elif field in _BOOLEAN_COLUMNS and isinstance(value, bool):
            event[field] = int(value)
        elif field in _BOOLEAN_COLUMNS and type(value) is int and value in (0, 1):
            event[field] = value
        elif field in _BOOLEAN_COLUMNS:
            return None
        elif field == "building_year":
            if isinstance(value, bool) or not isinstance(value, int):
                return None
            event[field] = value
        elif not _as_finite_number(value):
            return None
        else:
            event[field] = value

    for field in _DECISION_COLUMNS:
        value = decision[field]
        if field == "risk_level":
            event[field] = value
        elif not _as_finite_number(value):
            return None
        else:
            event[field] = value
    return event


def _write_event(event: Mapping[str, Any]) -> None:
    try:
        initialize_database()
        columns = ("timestamp", *_INPUT_COLUMNS, *_DECISION_COLUMNS)
        placeholders = ", ".join("?" for _ in columns)
        column_names = ", ".join(columns)
        values = tuple(event[column] for column in columns)
        with closing(_open_connection()) as connection:
            connection.execute(
                f"INSERT INTO analytics_events ({column_names}) "
                f"VALUES ({placeholders})",
                values,
            )
            connection.commit()
    except Exception:
        logger.exception("Failed to persist anonymized analytics event")


def log_analytics_event(input_data: dict, decision: dict) -> bool:
    event = _prepare_event(input_data, decision)
    if event is None:
        return False

    try:
        _writer.submit(_write_event, event)
    except RuntimeError:
        logger.exception("Unable to queue anonymized analytics event")
        return False
    return True
