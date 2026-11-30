"""White-box tests for the less common paths through the API routers and
the helpers they call: GitHub failures and races (app/api/github.py), the
admin import controls (app/api/admin.py), re-analysis with an answered
question (app/api/analysis.py), timezone-aware timestamps in analytics,
a duplicate candidate with no loadable source, a fully complete report
with no export warnings, and a few pure helpers (questions, explain,
importer, store, markdown, thresholds). Each test names the behaviour,
not the line, but exists because no other test reached that branch."""

import threading
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import update

import app.api.analysis as analysis_module
import app.api.github as github_api
from app.analysis.questions import is_field_verified
from app.analysis.schema import (
    EnvironmentDetail,
    ExtractedField,
    ExtractionResult,
    Label,
    RawExtractionResult,
    RawFollowUpQuestion,
)
from app.api import admin as admin_api
from app.api.analytics import read_analytics
from app.api.duplicates import read_candidates
from app.api.generated_report import warnings
from app.config import get_settings
from app.corpus import sync
from app.corpus.explain import _terms
from app.corpus.importer import ImportFileError, parse_csv
from app.github import client as github_client
from app.models.core import BugReport
from app.models.corpus import DuplicateCandidate
from app.report import store
from app.report.markdown import render_markdown
from app.report.template import assemble_report
from tests.api.test_admin import _signed_in_admin
from tests.api.test_github import TOKEN, FakeGitHub, _analysed_report, _connected
from tests.conftest import TestingSessionLocal, create_report, register_and_login

REPORT_TEXT = "Login crashes when I enter a wrong password and click submit."


@pytest.fixture
def fake_github(monkeypatch) -> FakeGitHub:
    fake = FakeGitHub()
    monkeypatch.setattr(github_client, "_send", fake)
    return fake


def _github_down(*args, **kwargs):
    raise github_client.GitHubError(500, "GitHub returned an error (500). Try again.")


# --- GitHub router -----------------------------------------------------------


class TestGitHubConnectionEdges:
    def test_github_being_down_while_connecting_is_a_502(self, client, fake_github, monkeypatch):
        register_and_login(client)
        monkeypatch.setattr(github_client, "authenticated_login", _github_down)

        response = client.put("/api/github/connection", json={"token": TOKEN})

        assert response.status_code == 502
        assert client.get("/api/github/connection").json()["connected"] is False

    def test_connecting_another_account_clears_the_chosen_repository(
        self, client, fake_github, monkeypatch
    ):
        _connected(client)
        assert client.get("/api/github/connection").json()["repository"] == "octocat/app"
        monkeypatch.setattr(github_client, "authenticated_login", lambda token: "hubot")

        response = client.put("/api/github/connection", json={"token": TOKEN})

        assert response.json() == {"connected": True, "login": "hubot", "repository": None}

    def test_reconnecting_the_same_account_keeps_the_repository(self, client, fake_github):
        _connected(client)

        response = client.put("/api/github/connection", json={"token": TOKEN})

        assert response.json()["repository"] == "octocat/app"

    def test_disconnecting_when_not_connected_is_still_204(self, client, fake_github):
        register_and_login(client)

        assert client.delete("/api/github/connection").status_code == 204

    def test_a_server_whose_key_was_removed_is_503(self, client, fake_github, monkeypatch):
        _connected(client)
        monkeypatch.setattr(get_settings(), "token_encryption_key", "")

        response = client.get("/api/github/repositories")

        assert response.status_code == 503

    def test_a_token_saved_under_an_old_key_asks_to_connect_again(
        self, client, fake_github, monkeypatch
    ):
        _connected(client)
        monkeypatch.setattr(get_settings(), "token_encryption_key", Fernet.generate_key().decode())

        response = client.get("/api/github/repositories")

        assert response.status_code == 409
        assert "Connect it again" in response.json()["detail"]

    def test_github_down_while_listing_repositories_is_a_502(
        self, client, fake_github, monkeypatch
    ):
        _connected(client)
        monkeypatch.setattr(github_client, "issue_repositories", _github_down)

        assert client.get("/api/github/repositories").status_code == 502

    def test_github_down_while_choosing_a_repository_is_a_502(
        self, client, fake_github, monkeypatch
    ):
        _connected(client, repository=None)
        monkeypatch.setattr(github_client, "issue_repositories", _github_down)

        response = client.put(
            "/api/github/connection/repository", json={"repository": "octocat/app"}
        )

        assert response.status_code == 502


class TestGitHubIssueEdges:
    def test_an_analysed_report_without_a_chosen_repository_cannot_be_filed(
        self, client, fake_github, monkeypatch
    ):
        _connected(client, repository=None)
        report_id = _analysed_report(client, monkeypatch)

        response = client.post(f"/api/reports/{report_id}/github/issue", json={})

        assert response.status_code == 409
        assert response.json()["detail"] == "Connect GitHub and choose a repository first"
        assert fake_github.posts() == []

    def test_a_confirm_that_loses_the_race_returns_the_winners_issue(
        self, client, fake_github, monkeypatch
    ):
        """Between this request's first check and its claim, another
        request files the issue. The claim then fails, and the issue the
        other request filed is returned instead of filing a second one."""
        _connected(client)
        report_id = _analysed_report(client, monkeypatch)
        real_preview = github_api._preview

        def other_request_files_first(db, report, user):
            with TestingSessionLocal() as other:
                other.execute(
                    update(BugReport)
                    .where(BugReport.id == UUID(report_id))
                    .values(
                        github_issue_url="https://github.com/octocat/app/issues/7",
                        github_issue_number=7,
                    )
                )
                other.commit()
            return real_preview(db, report, user)

        monkeypatch.setattr(github_api, "_preview", other_request_files_first)

        response = client.post(f"/api/reports/{report_id}/github/issue", json={})

        assert response.status_code == 200
        assert response.json() == {
            "issue_url": "https://github.com/octocat/app/issues/7",
            "issue_number": 7,
            "created": False,
        }
        assert fake_github.posts() == []


# --- Admin router: the import controls ---------------------------------------


class TestAdminImportEdges:
    def test_run_now_while_an_import_is_running_is_409(self, client):
        _signed_in_admin(client)
        client.put("/api/admin/corpus-sync", json={"repository": "acme/app"})
        lock: threading.Lock = sync._running
        lock.acquire()
        try:
            response = client.post("/api/admin/corpus-sync/run")
        finally:
            lock.release()

        assert response.status_code == 409
        assert response.json()["detail"] == "An import is already running."

    def test_a_background_run_that_finds_another_running_still_closes_its_session(self):
        closed: list[bool] = []
        session = SimpleNamespace(close=lambda: closed.append(True))
        lock: threading.Lock = sync._running
        lock.acquire()
        try:
            admin_api._run_in_background(session, "acme/app")
        finally:
            lock.release()

        assert closed == [True]


class TestThresholdEdges:
    def test_changing_the_thresholds_twice_updates_the_stored_rows(self, client):
        _signed_in_admin(client)
        url = "/api/admin/settings/duplicate-thresholds"
        client.put(url, json={"likely": 0.9, "possible": 0.7})

        response = client.put(url, json={"likely": 0.85, "possible": 0.5})

        assert response.json()["likely"] == 0.85
        assert response.json()["possible"] == 0.5

    def test_resetting_thresholds_that_were_never_changed_is_harmless(self, client):
        _signed_in_admin(client)

        response = client.delete("/api/admin/settings/duplicate-thresholds")

        assert response.status_code == 200
        assert response.json()["customised"] is False


# --- Analysis router ---------------------------------------------------------


class TestAnswersAcrossReanalysis:
    def _analyse(self, client, monkeypatch, report_id, raw: RawExtractionResult):
        monkeypatch.setattr(analysis_module, "extract", lambda text: raw)
        return client.post(f"/api/reports/{report_id}/analyze").json()

    def test_answering_the_environment_question_records_it_as_a_detail(self, client, monkeypatch):
        register_and_login(client)
        report_id = create_report(client, REPORT_TEXT).json()["id"]
        analysed = self._analyse(client, monkeypatch, report_id, RawExtractionResult())
        question = next(q for q in analysed["questions"] if q["field"] == "environment")

        response = client.post(
            f"/api/reports/{report_id}/questions/{question['id']}/answer",
            json={"answer": "Chrome on Windows 11"},
        )

        environment = response.json()["extraction"]["environment"]
        assert {"name": "additional", "value": "Chrome on Windows 11"}.items() <= environment[
            0
        ].items()

    def test_an_answered_question_is_not_asked_again_after_reanalysis(self, client, monkeypatch):
        """A model question about something the template has no field for
        is answered, then the model proposes it again on re-analysis: the
        answer is kept and the question is not duplicated."""
        register_and_login(client)
        report_id = create_report(client, REPORT_TEXT).json()["id"]
        raw = RawExtractionResult(
            proposed_questions=[
                RawFollowUpQuestion(
                    field="workaround", question="Is there a workaround?", reason="Helps users"
                )
            ]
        )
        analysed = self._analyse(client, monkeypatch, report_id, raw)
        question = next(q for q in analysed["questions"] if q["field"] == "workaround")
        client.post(
            f"/api/reports/{report_id}/questions/{question['id']}/answer",
            json={"answer": "Restarting the app"},
        )

        again = self._analyse(client, monkeypatch, report_id, raw)

        workaround = [q for q in again["questions"] if q["field"] == "workaround"]
        assert len(workaround) == 1
        assert workaround[0]["answer"] == "Restarting the app"


# --- Analytics: timestamps as PostgreSQL returns them -------------------------


class _Rows:
    def __init__(self, rows):
        self._rows = rows

    def scalars(self):
        return iter(self._rows)

    def all(self):
        return self._rows


class TestAnalyticsTimezones:
    def test_a_timezone_aware_created_at_is_counted_in_its_week(self):
        """PostgreSQL returns aware datetimes (SQLite, used elsewhere in the
        suite, returns naive ones); both must land in the same week."""
        now = datetime.now(UTC)
        report = SimpleNamespace(id=uuid4(), severity="High", created_at=now)
        results = [_Rows([report]), _Rows([])]
        db = SimpleNamespace(execute=lambda statement: results.pop(0))

        analytics = read_analytics(SimpleNamespace(id=uuid4()), db)

        assert analytics.by_week[-1].count == 1
        severities = {c.name: c.count for c in analytics.by_severity}
        assert severities["High"] == 1


# --- Duplicates and the generated report ---------------------------------------


class TestCandidatesWithoutASource:
    def test_a_candidate_whose_source_did_not_load_is_left_out(self):
        report = BugReport(id=uuid4(), user_id=uuid4(), original_text="x" * 20)
        report.duplicate_candidates.append(
            DuplicateCandidate(score=0.9, label="Likely duplicate", rank=1)
        )

        with TestingSessionLocal() as db:
            result = read_candidates(db, report)

        assert result.candidates == []


def _explicit(value: str) -> ExtractedField:
    return ExtractedField(value=value, source_quote=value, label=Label.EXPLICIT)


def _complete_extraction() -> ExtractionResult:
    return ExtractionResult(
        title=_explicit("Login crashes"),
        summary=_explicit("The login page crashes"),
        expected_behaviour=_explicit("An error message"),
        actual_behaviour=_explicit("The app closes"),
        frequency=_explicit("Every time"),
        steps=[_explicit("Open login"), _explicit("Enter a wrong password")],
        environment=[
            EnvironmentDetail(
                name="browser", value="Chrome", source_quote="chrome", label="Explicit"
            )
        ],
        error_messages=[],
    )


class TestCompleteReport:
    def test_a_complete_report_with_no_open_questions_has_no_warnings(self):
        report = BugReport(original_text="x" * 20)
        store.replace_model_result(report, _complete_extraction())

        assert warnings(report) == []

    def test_logs_alone_under_additional_information_render_as_a_code_block(self):
        extraction = _complete_extraction().model_copy(
            update={"frequency": ExtractedField(value=None, source_quote=None, label="Missing")}
        )

        markdown = render_markdown(assemble_report(extraction, {}, None, "Traceback: boom"))

        assert "## Additional Information\n\n```\nTraceback: boom\n```" in markdown


# --- Small pure helpers --------------------------------------------------------


class TestStoreEnvironmentEdges:
    def test_a_stated_detail_already_shown_is_not_added_twice(self):
        report = BugReport(original_text="x" * 20)
        store.replace_model_result(report, _complete_extraction())
        repeat = EnvironmentDetail(
            name="browser", value="Firefox", source_quote="firefox", label="Explicit"
        )

        store.add_stated_environment(report, [repeat])

        browsers = [d for d in report.environment_details if d.name == "browser"]
        assert [d.value for d in browsers] == ["Chrome"]

    def test_removing_a_detail_only_the_person_added_leaves_nothing_behind(self):
        report = BugReport(original_text="x" * 20)
        store.set_environment_detail(report, "device", "Pixel 8")

        store.remove_environment_detail(report, "device")

        assert report.environment_details == []


def test_a_field_name_the_extraction_does_not_have_is_never_verified():
    assert is_field_verified(_complete_extraction(), "workaround") is False


def test_a_word_that_folds_into_a_stopword_is_not_a_key_term():
    counts, _ = _terms("theirs crashes")

    assert "their" not in counts
    assert counts["crash"] == 1


def test_an_empty_csv_file_is_rejected():
    with pytest.raises(ImportFileError, match="The CSV file is empty"):
        parse_csv("")
