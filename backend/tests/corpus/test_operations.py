"""White-box tests for the operator-facing corpus code: the command lines
(app/corpus/cli.py, app/admin.py), the real embedding wrapper
(app/corpus/embedding.py), the one network call of the issue fetcher
(app/corpus/github.py `_get_page`), the background schedule
(app/corpus/scheduler.py), and the PostgreSQL scoring path of the
duplicate search (app/corpus/search.py).

Nothing here touches the network, downloads a model or needs PostgreSQL:
each boundary (urlopen, fastembed, the thread, the database session) is
replaced with a small fake, so the code on our side of it runs for real."""

import io
import json
import runpy
import sys
import types
import urllib.error
import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from sqlalchemy.dialects import postgresql

import app.admin as admin_cli
import app.corpus.github as corpus_github
import app.db as app_db
from app.config import get_settings
from app.corpus import cli, embedding, scheduler, search, sync
from app.corpus.github import GitHubFetchError, GitHubRateLimitError
from app.models.core import BugReport
from app.models.corpus import CorpusIssue
from tests.conftest import TestingSessionLocal, register_user

# Captured at import time, before the autouse fixture in conftest.py swaps
# `embedding.embed` for the deterministic fake.
REAL_EMBED = embedding.embed


# --- app/admin.py command line ----------------------------------------------


@pytest.fixture
def cli_database(monkeypatch):
    """Both command lines open `app.db.SessionLocal`; point it at the test
    database."""
    monkeypatch.setattr(app_db, "SessionLocal", TestingSessionLocal)


class TestAdminCommandLine:
    def test_list_admins_says_when_there_are_none(self, cli_database, capsys):
        assert admin_cli.main(["list-admins"]) == 0
        assert capsys.readouterr().out.strip() == "There are no administrators yet."

    def test_make_admin_then_list_admins(self, client, cli_database, capsys):
        register_user(client, "boss@example.com")

        assert admin_cli.main(["make-admin", "boss@example.com"]) == 0
        assert admin_cli.main(["list-admins"]) == 0

        out = capsys.readouterr().out
        assert "boss@example.com is now an administrator." in out
        assert out.strip().endswith("boss@example.com")

    def test_granting_twice_says_so_and_changes_nothing(self, client, cli_database, capsys):
        register_user(client, "boss@example.com")
        admin_cli.main(["make-admin", "boss@example.com"])

        assert admin_cli.main(["make-admin", "boss@example.com"]) == 0
        assert "is already an administrator" in capsys.readouterr().out

    def test_revoking_from_a_non_admin_says_so(self, client, cli_database, capsys):
        register_user(client, "member@example.com")

        assert admin_cli.main(["revoke-admin", "member@example.com"]) == 0
        assert "is not an administrator" in capsys.readouterr().out

    def test_an_unknown_email_exits_with_1(self, cli_database, capsys):
        assert admin_cli.main(["make-admin", "nobody@example.com"]) == 1
        assert "No account with the email" in capsys.readouterr().err

    def test_running_the_module_calls_main_and_exits(self, cli_database, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["app.admin", "list-admins"])
        monkeypatch.delitem(sys.modules, "app.admin", raising=False)

        with pytest.raises(SystemExit) as exited:
            runpy.run_module("app.admin", run_name="__main__")

        assert exited.value.code == 0


# --- app/corpus/cli.py -------------------------------------------------------


class TestCorpusCommandLine:
    def test_a_failed_fetch_exits_with_1_and_writes_nothing(self, monkeypatch, tmp_path, capsys):
        def refuse(*args):
            raise GitHubFetchError("Repository not found")

        monkeypatch.setattr(cli, "fetch_issues", refuse)
        out = tmp_path / "issues.json"

        assert cli.main(["fetch-github", "acme/app", "--out", str(out)]) == 1
        assert "Fetch failed: Repository not found" in capsys.readouterr().err
        assert not out.exists()

    def test_import_reads_a_file_into_the_corpus(self, cli_database, tmp_path, capsys):
        path = tmp_path / "issues.json"
        path.write_text(
            json.dumps(
                [{"id": "acme/app#1", "title": "Crash", "body": "It crashes", "url": "https://x/1"}]
            ),
            encoding="utf-8",
        )

        assert cli.main(["import", str(path)]) == 0

        assert "Imported 1 new, updated 0, skipped 0." in capsys.readouterr().out
        with TestingSessionLocal() as db:
            assert db.query(CorpusIssue).count() == 1

    def test_import_of_an_unsupported_file_exits_with_1(self, cli_database, tmp_path, capsys):
        path = tmp_path / "issues.txt"
        path.write_text("hello", encoding="utf-8")

        assert cli.main(["import", str(path)]) == 1
        assert "Import failed: Unsupported file type .txt" in capsys.readouterr().err

    def test_running_the_module_calls_main_and_exits(self, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["app.corpus.cli", "--help"])
        monkeypatch.delitem(sys.modules, "app.corpus.cli", raising=False)

        with pytest.raises(SystemExit) as exited:
            runpy.run_module("app.corpus.cli", run_name="__main__")

        assert exited.value.code == 0


# --- app/corpus/embedding.py -------------------------------------------------


class _Vector(list):
    def tolist(self):
        return list(self)


class _FakeTextEmbedding:
    instances: list["_FakeTextEmbedding"] = []

    def __init__(self, model_name: str, cache_dir: str):
        self.model_name = model_name
        self.cache_dir = cache_dir
        self.seen: list[list[str]] = []
        _FakeTextEmbedding.instances.append(self)

    def embed(self, texts):
        self.seen.append(list(texts))
        return [_Vector([float(len(text)), 1.0]) for text in texts]


@pytest.fixture
def fake_fastembed(monkeypatch):
    """Stands in for the fastembed package, so the real wrapper runs without
    downloading or loading the model."""
    _FakeTextEmbedding.instances = []
    module = types.ModuleType("fastembed")
    module.TextEmbedding = _FakeTextEmbedding
    monkeypatch.setitem(sys.modules, "fastembed", module)
    monkeypatch.setattr(embedding, "_model", None)
    return module


class TestEmbedding:
    def test_nothing_to_embed_loads_nothing(self, fake_fastembed):
        assert REAL_EMBED([]) == []
        assert _FakeTextEmbedding.instances == []

    def test_the_model_is_loaded_once_and_long_texts_are_trimmed(self, fake_fastembed):
        long_text = "x" * (embedding.MAX_EMBEDDED_CHARACTERS + 500)

        first = REAL_EMBED(["short", long_text])
        REAL_EMBED(["again"])

        assert first == [[5.0, 1.0], [float(embedding.MAX_EMBEDDED_CHARACTERS), 1.0]]
        assert len(_FakeTextEmbedding.instances) == 1
        model = _FakeTextEmbedding.instances[0]
        assert model.model_name == embedding.EMBEDDING_MODEL
        assert model.cache_dir == get_settings().embedding_cache_dir

    def test_a_model_that_cannot_load_becomes_a_clear_error(self, fake_fastembed):
        def broken(**kwargs):
            raise OSError("download failed")

        fake_fastembed.TextEmbedding = broken

        with pytest.raises(embedding.EmbeddingUnavailableError, match="OSError"):
            REAL_EMBED(["text"])


# --- app/corpus/github.py, the network call ----------------------------------


class _Response(io.BytesIO):
    def __init__(self, payload, headers):
        super().__init__(json.dumps(payload).encode())
        self.headers = headers

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _http_error(code: int, headers: dict | None = None):
    return urllib.error.HTTPError("https://api.github.com/x", code, "refused", headers, None)


class TestGetPage:
    def test_a_page_and_its_next_link_are_returned_with_the_token_sent(self, monkeypatch):
        sent = []

        def fake_urlopen(request, timeout):
            sent.append(request)
            return _Response([{"number": 1}], {"Link": '<https://api.github.com/p2>; rel="next"'})

        monkeypatch.setattr(corpus_github.urllib.request, "urlopen", fake_urlopen)

        issues, next_url = corpus_github._get_page("https://api.github.com/p1", "tok")

        assert issues == [{"number": 1}]
        assert next_url == "https://api.github.com/p2"
        assert sent[0].get_header("Authorization") == "Bearer tok"

    def test_without_a_token_no_authorization_header_is_sent(self, monkeypatch):
        sent = []

        def fake_urlopen(request, timeout):
            sent.append(request)
            return _Response([], {})

        monkeypatch.setattr(corpus_github.urllib.request, "urlopen", fake_urlopen)

        assert corpus_github._get_page("https://api.github.com/p1", None) == ([], None)
        assert sent[0].get_header("Authorization") is None

    @pytest.mark.parametrize(
        ("headers", "expect_reset"),
        [
            ({"x-ratelimit-reset": "1893456000"}, datetime(2030, 1, 1, tzinfo=UTC)),
            ({"retry-after": "60"}, "about-a-minute"),
            ({"retry-after": "soon"}, None),
            (None, None),
        ],
    )
    def test_a_rate_limit_carries_when_it_lifts(self, monkeypatch, headers, expect_reset):
        def fake_urlopen(request, timeout):
            raise _http_error(403, headers)

        monkeypatch.setattr(corpus_github.urllib.request, "urlopen", fake_urlopen)

        with pytest.raises(GitHubRateLimitError) as raised:
            corpus_github._get_page("https://api.github.com/p1", None)

        reset_at = raised.value.reset_at
        if expect_reset == "about-a-minute":
            assert 0 < (reset_at - datetime.now(UTC)).total_seconds() <= 60
        else:
            assert reset_at == expect_reset

    @pytest.mark.parametrize(
        ("error", "message"),
        [
            (_http_error(404), "Repository not found"),
            (_http_error(500), "GitHub returned HTTP 500"),
            (urllib.error.URLError("no route"), "Could not reach GitHub: no route"),
        ],
    )
    def test_other_failures_become_fetch_errors(self, monkeypatch, error, message):
        def fake_urlopen(request, timeout):
            raise error

        monkeypatch.setattr(corpus_github.urllib.request, "urlopen", fake_urlopen)

        with pytest.raises(GitHubFetchError, match=message) as raised:
            corpus_github._get_page("https://api.github.com/p1", None)

        assert not isinstance(raised.value, GitHubRateLimitError)


# --- app/corpus/scheduler.py -------------------------------------------------


class TestScheduler:
    def test_a_positive_interval_starts_one_daemon_thread(self, monkeypatch):
        started = []

        class FakeThread:
            def __init__(self, target, args, name, daemon):
                self.target, self.args, self.name, self.daemon = target, args, name, daemon

            def start(self):
                started.append(self)

        monkeypatch.setattr(get_settings(), "corpus_sync_interval_minutes", 15)
        monkeypatch.setattr(scheduler.threading, "Thread", FakeThread)

        stop = scheduler.start(TestingSessionLocal)

        assert stop is not None and not stop.is_set()
        (thread,) = started
        assert thread.target is scheduler._loop
        assert thread.args == (stop, TestingSessionLocal, 15 * 60)
        assert thread.daemon is True

    def test_the_loop_runs_after_the_first_delay_then_every_interval_until_stopped(
        self, monkeypatch
    ):
        waits: list[int] = []
        runs: list[object] = []

        class FakeStop:
            def wait(self, seconds):
                waits.append(seconds)
                return len(waits) > 2  # two runs, then stop

        monkeypatch.setattr(scheduler, "run_once", runs.append)

        scheduler._loop(FakeStop(), TestingSessionLocal, 900)

        assert waits == [scheduler._FIRST_RUN_DELAY_SECONDS, 900, 900]
        assert runs == [TestingSessionLocal, TestingSessionLocal]

    def test_a_run_that_finds_another_running_is_skipped_quietly(self, monkeypatch, caplog):
        def busy(*args):
            raise sync.SyncBusyError("An import is already running.")

        monkeypatch.setattr(sync, "configured_repository", lambda db: "acme/app")
        monkeypatch.setattr(sync, "run_sync", busy)

        with caplog.at_level("INFO", logger=scheduler.logger.name):
            scheduler.run_once(TestingSessionLocal)

        assert "already running" in caplog.text

    def test_no_repository_means_nothing_runs(self, monkeypatch):
        monkeypatch.setattr(
            sync, "run_sync", lambda *a: pytest.fail("nothing should run without a repository")
        )

        scheduler.run_once(TestingSessionLocal)


# --- app/corpus/search.py, PostgreSQL scoring ---------------------------------


class _Result:
    def __init__(self, rows):
        self._rows = rows

    def all(self):
        return self._rows


class _FakePostgresSession:
    """Answers the two distance queries the way pgvector would, and keeps
    the statements so the test can check what was asked."""

    def __init__(self, corpus_rows, own_rows):
        self.results = [_Result(corpus_rows), _Result(own_rows)]
        self.statements = []

    def get_bind(self):
        return SimpleNamespace(dialect=SimpleNamespace(name="postgresql"))

    def execute(self, statement):
        self.statements.append(statement)
        return self.results.pop(0)


class TestPostgresScoring:
    def test_distances_become_similarity_scores_from_both_sources(self):
        issue_id, report_id = uuid.uuid4(), uuid.uuid4()
        db = _FakePostgresSession(
            corpus_rows=[SimpleNamespace(id=issue_id, distance=0.25)],
            own_rows=[SimpleNamespace(report_id=report_id, distance=0.5)],
        )
        report = BugReport(id=uuid.uuid4(), user_id=uuid.uuid4(), original_text="x" * 20)

        scored = search._score_candidates(db, report, [0.1] * 384)

        assert [(s.source, s.id, s.score) for s in scored] == [
            ("corpus", issue_id, 0.75),
            ("report", report_id, 0.5),
        ]
        compiled = [str(s.compile(dialect=postgresql.dialect())) for s in db.statements]
        assert all("<=>" in sql for sql in compiled)
        assert "bug_reports.user_id" in compiled[1]  # own reports only (NFR-15)

    def test_a_zero_vector_has_no_similarity(self):
        assert search._cosine([0.0, 0.0], [1.0, 0.0]) == 0.0
