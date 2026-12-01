"""Tests for GET /api/analytics and GET /api/analytics/missing-fields
(app/api/analytics.py, US-29, US-30): three series and the most commonly
missing fields, built from the signed-in user's own reports, and the empty
state."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import event, update

import app.api.analysis as analysis_module
from app.analysis.schema import RawExtractionResult
from app.models.core import BugReport
from tests.conftest import TestingSessionLocal, create_report, engine, register_and_login

ESSENTIAL = ["expected_behaviour", "actual_behaviour", "frequency", "steps", "environment"]


def _analysed_report(client, text: str) -> dict:
    """Creates and analyses a report with nothing extracted, so every
    essential field is missing. The caller has already faked `extract`."""
    report_id = create_report(client, text).json()["id"]
    return client.post(f"/api/reports/{report_id}/analyze").json() | {"id": report_id}


def _queries_for(client, url: str) -> int:
    """How many SQL statements one GET runs."""
    statements: list[str] = []

    def record(conn, cursor, statement, *args):
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    try:
        client.get(url)
    finally:
        event.remove(engine, "before_cursor_execute", record)
    return len(statements)


class TestMissingFields:
    """US-30 criterion 1 (DEF-03)."""

    def test_the_number_of_queries_does_not_grow_with_the_reports(self, client, monkeypatch):
        """Each report's fields are loaded together, not with two queries
        per report: against the hosted database every query is a network
        round trip, and the Dashboard waited on one pair per report."""
        monkeypatch.setattr(analysis_module, "extract", lambda text: RawExtractionResult())
        register_and_login(client)
        _analysed_report(client, "The settings page crashes when I click save.")
        with_one = _queries_for(client, "/api/analytics/missing-fields")
        for n in range(5):
            _analysed_report(client, f"The upload button number {n} does nothing at all.")

        assert _queries_for(client, "/api/analytics/missing-fields") == with_one

    def test_no_analysed_report_is_the_empty_state(self, client):
        register_and_login(client)
        create_report(client, "A draft that was never analysed, so nothing is known.")

        body = client.get("/api/analytics/missing-fields").json()

        assert body["analysed_reports"] == 0
        assert [f["field"] for f in body["fields"]] == ESSENTIAL
        assert all(f["count"] == 0 for f in body["fields"])

    def test_fields_are_ranked_by_how_many_analysed_reports_miss_them(self, client, monkeypatch):
        monkeypatch.setattr(analysis_module, "extract", lambda text: RawExtractionResult())
        register_and_login(client)
        first = _analysed_report(client, "The settings page crashes when I click save.")
        _analysed_report(client, "The upload button does nothing on the profile page.")
        create_report(client, "A draft that was never analysed, so it does not count.")
        frequency = next(q for q in first["questions"] if q["field"] == "frequency")
        client.post(
            f"/api/reports/{first['id']}/questions/{frequency['id']}/answer",
            json={"answer": "Every time"},
        )

        body = client.get("/api/analytics/missing-fields").json()

        assert body["analysed_reports"] == 2
        ranked = [(f["field"], f["name"], f["count"]) for f in body["fields"]]
        assert ranked == [
            ("expected_behaviour", "Expected behaviour", 2),
            ("actual_behaviour", "Actual behaviour", 2),
            ("steps", "Reproduction steps", 2),
            ("environment", "Environment", 2),
            ("frequency", "Frequency", 1),
        ]

    def test_another_users_reports_never_count(self, client, monkeypatch):
        """NFR-15."""
        monkeypatch.setattr(analysis_module, "extract", lambda text: RawExtractionResult())
        register_and_login(client, "owner@example.com")
        _analysed_report(client, "The settings page crashes when I click save.")
        client.post("/api/auth/logout")
        register_and_login(client, "someone-else@example.com")

        assert client.get("/api/analytics/missing-fields").json()["analysed_reports"] == 0

    def test_not_signed_in_returns_401(self, client):
        assert client.get("/api/analytics/missing-fields").status_code == 401


def _counts(series: list[dict]) -> dict[str, int]:
    return {item["name"]: item["count"] for item in series}


def test_no_reports_is_the_empty_state(client):
    """US-29 criterion 2."""
    register_and_login(client)

    body = client.get("/api/analytics").json()

    assert body["total_reports"] == 0
    assert body["by_week"] == []
    assert all(item["count"] == 0 for item in body["by_severity"] + body["by_category"])


def test_three_series_are_built_from_the_users_reports(client):
    """US-29 criterion 1: by severity, by category and over time."""
    register_and_login(client)
    crash = create_report(client, "The app crashes when I open my login page.").json()["id"]
    create_report(client, "There is a typo in the footer of the settings page.")
    create_report(client, "Never analysed, so this one has no triage yet.")
    client.get(f"/api/reports/{crash}/triage")

    body = client.get("/api/analytics").json()

    assert body["total_reports"] == 3
    severity = _counts(body["by_severity"])
    assert severity["High"] == 1
    assert severity["Not triaged"] == 2
    assert list(severity) == ["Critical", "High", "Medium", "Low", "Not triaged"]
    assert _counts(body["by_category"])["Authentication"] == 1
    assert sum(week["count"] for week in body["by_week"]) == 3


def test_another_users_reports_never_count(client):
    """NFR-15, applied to the dashboard."""
    register_and_login(client, "owner@example.com")
    create_report(client, "The app crashes when I open my login page.")
    client.post("/api/auth/logout")
    register_and_login(client, "other@example.com")

    assert client.get("/api/analytics").json()["total_reports"] == 0


def test_weeks_without_reports_are_listed_with_zero(client):
    register_and_login(client)
    create_report(client, "The app crashes when I open my login page.")
    three_weeks_ago = datetime.now(UTC) - timedelta(weeks=3)
    with TestingSessionLocal() as db:
        db.execute(update(BugReport).values(created_at=three_weeks_ago))
        db.commit()
    create_report(client, "A second report written this week, to compare.")

    weeks = client.get("/api/analytics").json()["by_week"]

    assert [week["count"] for week in weeks] == [1, 0, 0, 1]
    assert datetime.fromisoformat(weeks[0]["week_start"]).weekday() == 0


def test_not_signed_in_returns_401(client):
    assert client.get("/api/analytics").status_code == 401
