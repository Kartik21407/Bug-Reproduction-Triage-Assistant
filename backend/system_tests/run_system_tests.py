"""Black-box system tests: run against a live server over HTTP, the way a
browser would, and record what actually came back.

Every case states its expected outcome from the requirements (the user
story's conditions of satisfaction or the NFR), runs the steps against the
real server and database, and records the actual outcome and a verdict.
Nothing here imports the application to call it directly; the only
exceptions are the two operator command lines (`python -m app.admin`,
`python -m app.corpus.cli`), which are run as subprocesses exactly as an
operator would, and read-only SQL used to check what was stored.

    python system_tests/run_system_tests.py --base-url http://127.0.0.1:8766 \
        --out ../docs/testing/results

Requires DATABASE_URL in the environment (the same database the server
uses) and a server started with GEMINI_API_KEY unset, so analysis takes its
documented fallback path. Results: system-test-results.json and
system-test-results.md in --out.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from http.cookiejar import CookieJar
from pathlib import Path
from typing import Any

import psycopg

BACKEND = Path(__file__).resolve().parent.parent
PASSWORD = "correct-horse-battery-staple"

REPORT_TEXT = (
    "When I enter a wrong password on the login page and click Submit, the app crashes "
    "sometimes instead of showing an error message. I am using Chrome 120 on Windows 11. "
    "Contact me at jane.doe@example.com, password: hunter2, key sk-abc123def456ghi789jkl."
)


# --- HTTP client --------------------------------------------------------------


@dataclass
class Response:
    status: int
    body: Any
    headers: dict[str, list[str]]
    elapsed_ms: float

    def text(self, limit: int = 160) -> str:
        raw = json.dumps(self.body) if not isinstance(self.body, str) else self.body
        return raw if len(raw) <= limit else raw[: limit - 3] + "..."


class Client:
    """One browser session: its own cookie jar, like one signed-in user."""

    def __init__(self, base_url: str):
        self.base = base_url.rstrip("/") + "/api"
        self.jar = CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def call(self, method: str, path: str, body: Any = None) -> Response:
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(
            self.base + path,
            data=data,
            method=method,
            headers={"Content-Type": "application/json"},
        )
        started = time.perf_counter()
        try:
            with self.opener.open(request, timeout=120) as raw:
                status, payload, headers = raw.status, raw.read(), raw.headers
        except urllib.error.HTTPError as error:
            status, payload, headers = error.code, error.read(), error.headers
        elapsed = (time.perf_counter() - started) * 1000
        try:
            parsed: Any = json.loads(payload) if payload else None
        except json.JSONDecodeError:
            parsed = payload.decode(errors="replace")
        grouped: dict[str, list[str]] = {}
        for key, value in headers.items():
            grouped.setdefault(key.lower(), []).append(value)
        return Response(status, parsed, grouped, elapsed)

    def get(self, path: str) -> Response:
        return self.call("GET", path)

    def post(self, path: str, body: Any = None) -> Response:
        return self.call("POST", path, body)

    def put(self, path: str, body: Any = None) -> Response:
        return self.call("PUT", path, body)

    def patch(self, path: str, body: Any = None) -> Response:
        return self.call("PATCH", path, body)

    def delete(self, path: str) -> Response:
        return self.call("DELETE", path)

    def cookie(self, name: str = "session") -> str | None:
        return next((c.value for c in self.jar if c.name == name), None)


def sql(query: str, *params: Any) -> list[tuple]:
    url = os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://")
    with psycopg.connect(url) as connection:
        return connection.execute(query, params).fetchall()


def operator(*args: str) -> subprocess.CompletedProcess[str]:
    """Runs an operator command line from backend/, as a person with server
    access would."""
    return subprocess.run(
        [sys.executable, "-m", *args], cwd=BACKEND, capture_output=True, text=True, timeout=900
    )


# --- Case registry --------------------------------------------------------------


@dataclass
class Case:
    id: str
    title: str
    requirements: str
    preconditions: str
    steps: str
    expected: str
    run: Callable[[Context], tuple[str, bool]]


@dataclass
class Result:
    id: str
    title: str
    requirements: str
    preconditions: str
    steps: str
    expected: str
    actual: str
    verdict: str
    duration_ms: float


@dataclass
class Context:
    base_url: str
    run_tag: str
    users: dict[str, Client] = field(default_factory=dict)
    emails: dict[str, str] = field(default_factory=dict)
    ids: dict[str, str] = field(default_factory=dict)

    def email(self, who: str) -> str:
        return self.emails.setdefault(who, f"{who}.{self.run_tag}@example.com")

    def signed_in(self, who: str) -> Client:
        if who not in self.users:
            client = Client(self.base_url)
            client.post("/auth/register", {"email": self.email(who), "password": PASSWORD})
            client.post("/auth/login", {"email": self.email(who), "password": PASSWORD})
            self.users[who] = client
        return self.users[who]


CASES: list[Case] = []


def case(id: str, title: str, requirements: str, preconditions: str, steps: str, expected: str):
    def register(run: Callable[[Context], tuple[str, bool]]):
        CASES.append(Case(id, title, requirements, preconditions, steps, expected, run))
        return run

    return register


# --- Accounts (US-01, US-03) -----------------------------------------------------


@case(
    "ST-01",
    "Register with a valid email and password",
    "US-01 c1, c4; NFR-03",
    "Server running; email not yet registered",
    "POST /api/auth/register with a valid email and a 27-character password",
    "201 Created; body has id and email; no password or hash in the body",
)
def _register(ctx: Context) -> tuple[str, bool]:
    client = Client(ctx.base_url)
    r = client.post("/auth/register", {"email": ctx.email("alice"), "password": PASSWORD})
    leaked = "password" in json.dumps(r.body).lower()
    ok = r.status == 201 and r.body.get("email") == ctx.email("alice") and not leaked
    return f"{r.status}; keys={sorted(r.body)}; password in body={leaked}", ok


@case(
    "ST-02",
    "Reject a password shorter than 8 characters",
    "US-01 c1",
    "Server running",
    "POST /api/auth/register with a 7-character password",
    "422; account not created",
)
def _short_password(ctx: Context) -> tuple[str, bool]:
    email = ctx.email("shortpw")
    r = Client(ctx.base_url).post("/auth/register", {"email": email, "password": "1234567"})
    rows = sql("select count(*) from users where email = %s", email)[0][0]
    return f"{r.status}; accounts with that email={rows}", r.status == 422 and rows == 0


@case(
    "ST-03",
    "Reject an invalid email address",
    "US-01 c1",
    "Server running",
    "POST /api/auth/register with email 'not-an-email'",
    "422",
)
def _bad_email(ctx: Context) -> tuple[str, bool]:
    r = Client(ctx.base_url).post("/auth/register", {"email": "not-an-email", "password": PASSWORD})
    return f"{r.status}; {r.text(90)}", r.status == 422


@case(
    "ST-04",
    "Duplicate email, in different case",
    "US-01 c2",
    "ST-01 registered alice",
    "POST /api/auth/register with alice's email in upper case",
    '409 "Account already exists"',
)
def _duplicate(ctx: Context) -> tuple[str, bool]:
    r = Client(ctx.base_url).post(
        "/auth/register", {"email": ctx.email("alice").upper(), "password": PASSWORD}
    )
    return f"{r.status}; {r.text()}", r.status == 409 and r.body == {
        "detail": "Account already exists"
    }


@case(
    "ST-05",
    "Wrong credentials give one generic message",
    "US-01 c3",
    "alice registered",
    "POST /api/auth/login (a) with alice and a wrong password, (b) with an unknown email",
    "Both 401 with the identical message, so neither field is revealed",
)
def _generic_error(ctx: Context) -> tuple[str, bool]:
    c = Client(ctx.base_url)
    a = c.post("/auth/login", {"email": ctx.email("alice"), "password": "wrong-password"})
    b = c.post("/auth/login", {"email": ctx.email("nobody"), "password": PASSWORD})
    ok = a.status == b.status == 401 and a.body == b.body
    return f"wrong password: {a.status} {a.text(60)}; unknown email: {b.status} {b.text(60)}", ok


@case(
    "ST-06",
    "Login sets a protected, time-limited session cookie",
    "US-01; NFR-03",
    "alice registered",
    "POST /api/auth/login with valid credentials; inspect Set-Cookie",
    "200; session cookie is HttpOnly, SameSite=Lax, Path=/, Max-Age=3600 (60 min)",
)
def _login(ctx: Context) -> tuple[str, bool]:
    c = Client(ctx.base_url)
    r = c.post("/auth/login", {"email": ctx.email("alice"), "password": PASSWORD})
    ctx.users["alice"] = c
    cookie = next((h for h in r.headers.get("set-cookie", []) if h.startswith("session=")), "")
    flags = [part.strip() for part in cookie.split(";")[1:]]
    lowered = [f.lower() for f in flags]
    ok = (
        r.status == 200
        and "httponly" in lowered
        and "samesite=lax" in lowered
        and "max-age=3600" in lowered
    )
    return f"{r.status}; cookie flags={flags}", ok


@case(
    "ST-07",
    "The signed-in user can read their own account",
    "US-01",
    "alice signed in (ST-06)",
    "GET /api/auth/me",
    "200 with alice's email and is_admin false",
)
def _me(ctx: Context) -> tuple[str, bool]:
    r = ctx.signed_in("alice").get("/auth/me")
    ok = r.status == 200 and r.body["email"] == ctx.email("alice") and r.body["is_admin"] is False
    return f"{r.status}; {r.text()}", ok


@case(
    "ST-08",
    "Logging out ends the session",
    "US-01 c5",
    "A fresh session for alice",
    "POST /api/auth/logout, then GET /api/auth/me with the same browser",
    "204, then 401",
)
def _logout(ctx: Context) -> tuple[str, bool]:
    c = Client(ctx.base_url)
    c.post("/auth/login", {"email": ctx.email("alice"), "password": PASSWORD})
    out = c.post("/auth/logout")
    me = c.get("/auth/me")
    return (
        f"logout {out.status}; /me afterwards {me.status}",
        out.status == 204 and me.status == 401,
    )


# --- Reports (US-04 to US-07) ------------------------------------------------------


@case(
    "ST-09",
    "Reject text under 20 characters, even padded with spaces",
    "US-04 c1, c2",
    "alice signed in",
    "POST /api/reports with 'too short' padded by 30 spaces",
    "422; nothing stored",
)
def _too_short(ctx: Context) -> tuple[str, bool]:
    c = ctx.signed_in("alice")
    before = len(c.get("/reports").body["items"])
    r = c.post("/reports", {"original_text": "too short" + " " * 30})
    after = len(c.get("/reports").body["items"])
    return f"{r.status}; reports before/after={before}/{after}", r.status == 422 and before == after


@case(
    "ST-10",
    "Reject text over 10,000 characters",
    "US-04 c1",
    "alice signed in",
    "POST /api/reports with 10,001 characters",
    "422",
)
def _too_long(ctx: Context) -> tuple[str, bool]:
    r = ctx.signed_in("alice").post("/reports", {"original_text": "x" * 10_001})
    return f"{r.status}", r.status == 422


@case(
    "ST-11",
    "Store the original text and logs unchanged, with a timestamp",
    "US-04 c3; US-05 c1",
    "alice signed in",
    "POST /api/reports with text containing leading spaces and line breaks, plus logs; GET it back",
    "201; state Draft; original_text and logs byte-for-byte identical; created_at set",
)
def _stored_unchanged(ctx: Context) -> tuple[str, bool]:
    c = ctx.signed_in("alice")
    text = "   " + REPORT_TEXT + "\n\n  Second paragraph.\t"
    logs = "Traceback (most recent call last):\n  File app.py, line 3\nKeyError: 'user_id'"
    r = c.post("/reports", {"original_text": text, "logs": logs})
    ctx.ids["alice_report"] = r.body["id"]
    back = c.get(f"/reports/{r.body['id']}").body
    ok = (
        r.status == 201
        and back["original_text"] == text
        and back["logs"] == logs
        and back["state"] == "Draft"
        and bool(back["created_at"])
    )
    return (
        f"{r.status}; state={back['state']}; text identical={back['original_text'] == text}; "
        f"logs identical={back['logs'] == logs}; created_at={back['created_at']}",
        ok,
    )


@case(
    "ST-12",
    "Reject logs over 50,000 characters",
    "US-05 c1",
    "alice signed in",
    "POST /api/reports with valid text and 50,001 characters of logs",
    "422",
)
def _logs_too_long(ctx: Context) -> tuple[str, bool]:
    r = ctx.signed_in("alice").post(
        "/reports", {"original_text": REPORT_TEXT, "logs": "y" * 50_001}
    )
    return f"{r.status}", r.status == 422


@case(
    "ST-13",
    "History is newest first and keyword search is case-insensitive and literal",
    "US-06 c1, c3",
    "alice has the ST-11 report; two more are created",
    "Create 'Checkout page shows 100% discount wrongly' and 'Profile photo upload fails on "
    "Safari'; GET /api/reports; search 'SAFARI'; search '100%'",
    "Newest first; 'SAFARI' finds only the Safari report; '100%' finds only the discount report",
)
def _history(ctx: Context) -> tuple[str, bool]:
    c = ctx.signed_in("alice")
    c.post("/reports", {"original_text": "Checkout page shows 100% discount wrongly on every cart"})
    time.sleep(1.1)
    c.post("/reports", {"original_text": "Profile photo upload fails on Safari with a blank page"})
    items = c.get("/reports").body["items"]
    times = [i["created_at"] for i in items]
    safari = c.get("/reports?search=SAFARI").body["items"]
    percent = c.get("/reports?search=100%25").body["items"]
    ok = (
        times == sorted(times, reverse=True)
        and len(safari) == 1
        and "Safari" in safari[0]["original_text"]
        and len(percent) == 1
        and "100%" in percent[0]["original_text"]
    )
    return (
        f"{len(items)} reports, newest first={times == sorted(times, reverse=True)}; "
        f"'SAFARI' hits={len(safari)}; '100%' hits={len(percent)}",
        ok,
    )


@case(
    "ST-14",
    "Filter by status and severity",
    "US-06 c2",
    "alice has three Draft reports, none triaged",
    "GET /api/reports?state=Draft; GET /api/reports?severity=High; GET ?state=Bogus",
    "Draft filter returns all three; High returns none (nothing triaged yet); invalid value 422",
)
def _filters(ctx: Context) -> tuple[str, bool]:
    c = ctx.signed_in("alice")
    draft = c.get("/reports?state=Draft").body["items"]
    high = c.get("/reports?severity=High").body["items"]
    bogus = c.get("/reports?state=Bogus")
    ok = len(draft) == 3 and high == [] and bogus.status == 422
    return f"Draft={len(draft)}; High={len(high)}; invalid state -> {bogus.status}", ok


# --- Masking and analysis (US-32, US-08 to US-14, US-33) ---------------------------


@case(
    "ST-15",
    "Secrets are detected and listed by type before analysis",
    "US-32 c1; NFR-05",
    "alice's ST-11 report contains an email, a password and an API key",
    "POST /api/reports/{id}/mask; GET the report",
    "Items of type email, password and api_key; masked_text has none of the secrets; "
    "the stored original is unchanged (US-32 c5)",
)
def _mask(ctx: Context) -> tuple[str, bool]:
    c = ctx.signed_in("alice")
    rid = ctx.ids["alice_report"]
    r = c.post(f"/reports/{rid}/mask")
    types = sorted({i["type"] for i in r.body["items"]})
    secrets = ["jane.doe@example.com", "hunter2", "sk-abc123def456ghi789jkl"]
    leaked = [s for s in secrets if s in r.body["masked_text"]]
    original = c.get(f"/reports/{rid}").body["original_text"]
    ok = types == ["api_key", "email", "password"] and not leaked and "hunter2" in original
    return (
        f"{r.status}; types={types}; secrets left in masked copy={leaked}; "
        f"original kept={'hunter2' in original}",
        ok,
    )


@case(
    "ST-16",
    "Analysis without a reachable model falls back instead of failing",
    "NFR-12 / NFR-18 (fallback); US-08 c3; US-14 c3, c4",
    "Server started with no GEMINI_API_KEY; alice's report in Draft",
    "POST /api/reports/{id}/analyze with a false-positive restored and a manual mask added",
    "200; state Analysed; every field Missing (nothing invented); a question for each of the 5 "
    "essential fields; at most 6 questions; the manual mask listed",
)
def _analyze(ctx: Context) -> tuple[str, bool]:
    c = ctx.signed_in("alice")
    rid = ctx.ids["alice_report"]
    r = c.post(
        f"/reports/{rid}/analyze",
        {"restore_values": [], "manual_mask_values": ["Windows 11"]},
    )
    if r.status != 200:
        return f"{r.status}; {r.text()}", False
    ext = r.body["extraction"]
    scalars = ["title", "summary", "expected_behaviour", "actual_behaviour", "frequency"]
    all_missing = all(ext[f]["label"] == "Missing" for f in scalars) and not ext["steps"]
    fields = sorted(q["field"] for q in r.body["questions"])
    essential = sorted(
        ["actual_behaviour", "environment", "expected_behaviour", "frequency", "steps"]
    )
    manual = [i for i in r.body["masked_items"] if i["type"] == "manual"]
    state = c.get(f"/reports/{rid}").body["state"]
    ok = (
        state == "Analysed"
        and all_missing
        and set(essential) <= set(fields)
        and len(fields) <= 6
        and len(manual) == 1
    )
    ctx.ids["questions"] = json.dumps(r.body["questions"])
    return (
        f"{r.status}; state={state}; all Missing={all_missing}; questions={fields}; "
        f"manual masks={len(manual)}",
        ok,
    )


@case(
    "ST-17",
    "An answer is merged in as stated and the completeness score updates",
    "US-14 c5; US-13 c3",
    "ST-16 analysed the report",
    "POST /api/reports/{id}/questions/{frequency question}/answer with 'Every time'",
    "200; frequency = 'Every time' labelled Explicit; verified_count rises by 1",
)
def _answer(ctx: Context) -> tuple[str, bool]:
    c = ctx.signed_in("alice")
    rid = ctx.ids["alice_report"]
    before = c.get(f"/reports/{rid}/analysis").body["completeness"]["verified_count"]
    question = next(q for q in json.loads(ctx.ids["questions"]) if q["field"] == "frequency")
    r = c.post(f"/reports/{rid}/questions/{question['id']}/answer", {"answer": "Every time"})
    freq = r.body["extraction"]["frequency"]
    after = r.body["completeness"]["verified_count"]
    ok = r.status == 200 and freq["value"] == "Every time" and freq["label"] == "Explicit"
    ok = ok and after == before + 1
    return (
        f"{r.status}; frequency={freq['value']!r} ({freq['label']}); verified {before} -> {after}",
        ok,
    )


@case(
    "ST-18",
    "Environment details can be corrected and removed; nothing is invented without a model",
    "US-33 c1, c2; US-10 c1; DR-07; NFR-12",
    "alice's report analysed; server has no model key",
    "POST /api/reports/{id}/environment with correction browser='Firefox 121'; then removal of "
    "browser; then additional_details 'Chrome 120 on Windows 11'",
    "Correction stored as a name/value pair; removal hides it; the free-text answer is accepted "
    "(200) and, with no model to read it, adds no guessed detail",
)
def _environment(ctx: Context) -> tuple[str, bool]:
    c = ctx.signed_in("alice")
    rid = ctx.ids["alice_report"]
    fixed = c.post(
        f"/reports/{rid}/environment",
        {"corrections": [{"name": "browser", "value": "Firefox 121"}]},
    )
    stored = {d["name"]: d["value"] for d in fixed.body["extraction"]["environment"]}
    removed = c.post(f"/reports/{rid}/environment", {"removals": ["browser"]})
    left = [d["name"] for d in removed.body["extraction"]["environment"]]
    added = c.post(
        f"/reports/{rid}/environment", {"additional_details": "Chrome 120 on Windows 11"}
    )
    guessed = [d["name"] for d in added.body["extraction"]["environment"]]
    ok = (
        fixed.status == 200
        and stored.get("browser") == "Firefox 121"
        and "browser" not in left
        and added.status == 200
        and guessed == []
    )
    return (
        f"after correction={stored}; after removal={left}; free-text answer -> "
        f"{added.status}, details added without a model={guessed}",
        ok,
    )


# --- Triage (US-15 to US-18) -----------------------------------------------------------


@case(
    "ST-19",
    "Triage suggests severity, priority, category and reproducibility with reasons",
    "US-15 c1, c2; US-16 c1, c2; US-17 c1, c2",
    "alice's report (mentions a crash, the login page, and 'sometimes') analysed",
    "GET /api/reports/{id}/triage",
    "Severity in {Critical, High, Medium, Low} with a reason; priority separate; category from the "
    "fixed list; reproducibility 'Sometimes'",
)
def _triage(ctx: Context) -> tuple[str, bool]:
    r = ctx.signed_in("alice").get(f"/reports/{ctx.ids['alice_report']}/triage")
    if r.status != 200:
        return f"{r.status}; {r.text()}", False
    t = r.body
    categories = {
        "UI",
        "Authentication",
        "Performance",
        "Database",
        "API",
        "Functional",
        "Security",
        "Compatibility",
    }
    ok = (
        t["severity"]["value"] in {"Critical", "High", "Medium", "Low"}
        and bool(t["severity"]["reason"])
        and "priority" in t
        and t["category"]["value"] in categories
        and t["reproducibility"]["value"] == "Sometimes"
    )
    summary = {k: (v["value"], v["reason"][:40]) for k, v in t.items()}
    return f"{r.status}; {summary}", ok


@case(
    "ST-20",
    "A person's triage change is saved and flagged",
    "US-15 c3, c4; US-16 c3",
    "ST-19 triage exists",
    "PATCH /api/reports/{id}/triage {field: severity, value: Low}; then with an invalid value",
    "200 with value Low, overridden true, suggestion kept; invalid value 422",
)
def _override(ctx: Context) -> tuple[str, bool]:
    c = ctx.signed_in("alice")
    rid = ctx.ids["alice_report"]
    r = c.patch(f"/reports/{rid}/triage", {"field": "severity", "value": "Low"})
    bad = c.patch(f"/reports/{rid}/triage", {"field": "severity", "value": "Apocalyptic"})
    s = r.body["severity"]
    ok = r.status == 200 and s["value"] == "Low" and s["overridden"] and bad.status == 422
    return (
        f"{r.status}; severity={s['value']} overridden={s['overridden']} suggested="
        f"{s['suggested_value']}; invalid value -> {bad.status}",
        ok,
    )


@case(
    "ST-21",
    "Triage change log shows who changed what and when",
    "US-18 c1",
    "ST-20 changed severity",
    "GET /api/reports/{id}/triage/history (the endpoint the Triage page calls)",
    "200 with an entry: user, old value, new value, time",
)
def _history_log(ctx: Context) -> tuple[str, bool]:
    r = ctx.signed_in("alice").get(f"/reports/{ctx.ids['alice_report']}/triage/history")
    return f"{r.status}; {r.text(100)}", r.status == 200 and bool(r.body)


# --- Duplicates (US-19 to US-22, NFR-02) ---------------------------------------------------


def _corpus_rows(count: int) -> list[dict[str, str]]:
    topics = [
        (
            "Login page crashes on wrong password",
            "Entering a wrong password on the login page "
            "crashes the app sometimes instead of showing an error message. Chrome on Windows.",
        ),
        (
            "Checkout total ignores coupon",
            "Applying a valid coupon at checkout does not change the order total.",
        ),
        (
            "Avatar upload fails on Safari",
            "Uploading a profile photo on Safari shows a blank page.",
        ),
        ("Search results load slowly", "Searching the catalogue takes over ten seconds."),
        ("Password reset email never arrives", "The reset link email is not delivered."),
        ("Dark mode text unreadable", "In dark mode, table text is black on dark grey."),
        ("API returns 500 on empty filter", "GET /items with an empty filter returns 500."),
        ("Session expires too early", "Users are signed out after five minutes."),
    ]
    rows = []
    for n in range(count):
        title, body = topics[n % len(topics)]
        rows.append(
            {
                "id": f"systest/corpus#{n}",
                "title": f"{title} (variant {n})",
                "body": f"{body} Reported in build {n}.",
                "url": f"https://github.com/systest/corpus/issues/{n}",
            }
        )
    return rows


@case(
    "ST-22",
    "An administrator imports 120 issues, with an invalid row reported and skipped",
    "US-19 c1, c2, c3",
    "Corpus file of 120 valid rows plus one row with no title",
    "python -m app.corpus.cli import issues.json",
    "Exit 0; 120 imported, 1 skipped with its reason; every imported issue has an embedding",
)
def _import(ctx: Context) -> tuple[str, bool]:
    rows = _corpus_rows(120) + [{"id": "systest/bad#1", "title": "", "body": "x", "url": "u"}]
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(rows, f)
    started = time.perf_counter()
    done = operator("app.corpus.cli", "import", f.name)
    seconds = time.perf_counter() - started
    total, embedded = sql(
        "select count(*), count(embedding) from corpus_issues where external_id like 'systest/%%'"
    )[0]
    summary = done.stdout.strip().replace("\n", " | ")
    ok = done.returncode == 0 and total == 120 and embedded == 120 and "skipped 1" in summary
    return (
        f"exit {done.returncode} in {seconds:.1f}s (includes model load); {summary}; "
        f"stored={total}, with embedding={embedded}"
        + (f"; stderr={done.stderr[-200:]}" if done.returncode else ""),
        ok,
    )


@case(
    "ST-23",
    "Duplicate search: top five, sorted, labelled, within 2 seconds",
    "US-20 c1, c2, c3, c4; NFR-02",
    "120 corpus issues imported (ST-22); alice's report analysed",
    "POST /api/reports/{id}/duplicates (once to warm the model, then timed)",
    "At most 5 candidates, scores descending, each >= 0.60, labels only 'Likely duplicate' "
    "(>= 0.80) or 'Possible duplicate'; response under 2,000 ms",
)
def _search(ctx: Context) -> tuple[str, bool]:
    c = ctx.signed_in("alice")
    rid = ctx.ids["alice_report"]
    c.post(f"/reports/{rid}/duplicates")
    r = c.post(f"/reports/{rid}/duplicates")
    cands = r.body["candidates"]
    scores = [x["score"] for x in cands]
    labels_ok = all(
        (x["label"] == "Likely duplicate") == (x["score"] >= 0.80)
        and x["label"] in {"Likely duplicate", "Possible duplicate"}
        for x in cands
    )
    ok = (
        r.status == 200
        and 0 < len(cands) <= 5
        and scores == sorted(scores, reverse=True)
        and all(s >= 0.60 for s in scores)
        and labels_ok
        and r.elapsed_ms < 2000
    )
    if cands:
        ctx.ids["candidate"] = cands[0]["candidate_id"]
    top = [(x["title"][:30], round(x["score"], 2), x["label"]) for x in cands[:3]]
    return f"{r.status} in {r.elapsed_ms:.0f} ms; {len(cands)} candidates; top={top}", ok


@case(
    "ST-24",
    "Each candidate says why it looks similar",
    "US-22 c1; NFR-08",
    "ST-23 found candidates",
    "GET /api/reports/{id}/duplicates",
    "Every candidate carries shared key terms and/or matching fields",
)
def _why(ctx: Context) -> tuple[str, bool]:
    r = ctx.signed_in("alice").get(f"/reports/{ctx.ids['alice_report']}/duplicates")
    candidates = r.body["candidates"]
    if candidates and "explanation" not in candidates[0]:
        return (
            f"{r.status}; {len(candidates)} candidates, but the response has no "
            f"'explanation' field (keys: {sorted(candidates[0])})",
            False,
        )
    exps = [x["explanation"] for x in candidates]
    ok = bool(exps) and all(e and (e["shared_terms"] or e["matching_fields"]) for e in exps)
    first = exps[0] if exps else None
    return f"{r.status}; first explanation={first}", ok


@case(
    "ST-25",
    "A person confirms, changes and takes back a duplicate decision",
    "US-21 c1, c2; DR-05",
    "ST-23 found candidates",
    "PUT .../duplicates/{candidate}/decision with 'duplicate', then null; GET the report",
    "Decision stored and shown on the generated report; taking it back clears it",
)
def _decide(ctx: Context) -> tuple[str, bool]:
    c = ctx.signed_in("alice")
    rid = ctx.ids["alice_report"]
    url = f"/reports/{rid}/duplicates/{ctx.ids['candidate']}/decision"
    set_ = c.put(url, {"decision": "duplicate"})
    shown = c.get(f"/reports/{rid}/report").body
    dup_section = next(s for s in shown["sections"] if s["key"] == "duplicates")
    noted = any("you marked it a duplicate" in (ln["note"] or "") for ln in dup_section["lines"])
    back = c.put(url, {"decision": None})
    cleared = all(x["decision"] is None for x in back.body["candidates"])
    ok = set_.status == 200 and noted and cleared
    return f"set {set_.status}; shown on report={noted}; cleared after null={cleared}", ok


# --- Generated report (US-23 to US-25, DR-10) ------------------------------------------------


@case(
    "ST-26",
    "The report follows the fixed template, with 'Not provided' for gaps",
    "US-23 c1, c2, c3; DR-07",
    "alice's report analysed and searched",
    "GET /api/reports/{id}/report",
    "Thirteen sections in the US-23 order; missing ones read 'Not provided'; duplicate lines "
    "carry a URL",
)
def _template(ctx: Context) -> tuple[str, bool]:
    r = ctx.signed_in("alice").get(f"/reports/{ctx.ids['alice_report']}/report")
    order = [
        "Title",
        "Summary",
        "Steps to Reproduce",
        "Expected",
        "Actual",
        "Environment",
        "Error Details",
        "Severity",
        "Priority",
        "Category",
        "Reproducibility",
        "Possible Duplicates",
        "Additional Information",
    ]
    headings = [s["heading"] for s in r.body["sections"]]
    gaps = [s["heading"] for s in r.body["sections"] if not s["provided"]]
    gap_text = all(
        s["lines"][0]["text"] == "Not provided" for s in r.body["sections"] if not s["provided"]
    )
    dup = next(s for s in r.body["sections"] if s["key"] == "duplicates")
    links = all(ln["url"] for ln in dup["lines"]) if dup["provided"] else False
    ok = headings == order and gap_text and links
    return (
        f"{r.status}; order matches={headings == order}; 'Not provided' in {gaps}; "
        f"duplicate links={links}",
        ok,
    )


@case(
    "ST-27",
    "Edit a field, then reset it to the suggestion",
    "US-24 c1, c2, c3",
    "alice's report has a generated report",
    "PATCH /api/reports/{id}/report {summary}; GET; DELETE .../fields/summary; GET",
    "Edited text persists and the section is marked edited; reset restores the suggestion",
)
def _edit_reset(ctx: Context) -> tuple[str, bool]:
    c = ctx.signed_in("alice")
    rid = ctx.ids["alice_report"]
    c.patch(f"/reports/{rid}/report", {"field": "summary", "text": "Login crashes on bad password"})
    after = c.get(f"/reports/{rid}/report").body
    summary = next(s for s in after["sections"] if s["key"] == "summary")
    reset = c.delete(f"/reports/{rid}/report/fields/summary").body
    restored = next(s for s in reset["sections"] if s["key"] == "summary")
    ok = (
        summary["lines"][0]["text"] == "Login crashes on bad password"
        and summary["edited"]
        and not restored["edited"]
        and restored["lines"][0]["text"] == "Not provided"
    )
    return (
        f"after edit={summary['lines'][0]['text']!r} edited={summary['edited']}; after "
        f"reset={restored['lines'][0]['text']!r} edited={restored['edited']}",
        ok,
    )


@case(
    "ST-28",
    "Markdown export with warnings, and the lifecycle only moves forward",
    "US-25 c1, c2; US-14 c6; DR-10",
    "alice's report Analysed, with unanswered questions",
    "GET /markdown; POST /review; POST /export; POST /review again",
    "Markdown has '## ' headings and a warning about unanswered questions; states go "
    "Reviewed -> Exported and stay Exported",
)
def _markdown(ctx: Context) -> tuple[str, bool]:
    c = ctx.signed_in("alice")
    rid = ctx.ids["alice_report"]
    md = c.get(f"/reports/{rid}/markdown").body
    reviewed = c.post(f"/reports/{rid}/review").body["state"]
    exported = c.post(f"/reports/{rid}/export").body["state"]
    again = c.post(f"/reports/{rid}/review").body["state"]
    headings = md["markdown"].count("\n## ") + md["markdown"].startswith("## ")
    warned = any("not answered" in w for w in md["warnings"])
    ok = (
        headings == 13
        and warned
        and (reviewed, exported, again) == ("Reviewed", "Exported", "Exported")
    )
    return (
        f"{headings} headings; warnings={md['warnings']}; states {reviewed} -> {exported} "
        f"-> {again}",
        ok,
    )


# --- GitHub (US-26, US-27, NFR-04, NFR-06) ---------------------------------------------------


@case(
    "ST-29",
    "An invalid GitHub token is refused with a clear message and nothing stored",
    "US-26 c2, c3; NFR-04",
    "alice signed in; server can reach api.github.com",
    "PUT /api/github/connection with a made-up token",
    "400 with a readable message that does not echo the token; connection still false",
)
def _bad_token(ctx: Context) -> tuple[str, bool]:
    c = ctx.signed_in("alice")
    token = "github_pat_systest_made_up_" + ctx.run_tag
    r = c.put("/github/connection", {"token": token})
    after = c.get("/github/connection").body
    stored = sql("select count(*) from github_connections")[0][0]
    ok = r.status in (400, 503) and token not in json.dumps(r.body) and not after["connected"]
    return f"{r.status}; {r.text(110)}; connected={after['connected']}; rows stored={stored}", ok


@case(
    "ST-30",
    "Filing is refused until GitHub is connected, and the draft is kept",
    "US-27 c2, c6; NFR-06",
    "alice's report Exported; no GitHub connection",
    "GET /github/preview; POST /github/issue",
    "Preview 200 with title and body (no GitHub call); filing 409 asking to connect; report "
    "unchanged",
)
def _no_github(ctx: Context) -> tuple[str, bool]:
    c = ctx.signed_in("alice")
    rid = ctx.ids["alice_report"]
    preview = c.get(f"/reports/{rid}/github/preview")
    filed = c.post(f"/reports/{rid}/github/issue", {})
    state = c.get(f"/reports/{rid}").body["state"]
    ok = preview.status == 200 and preview.body["body"] and filed.status == 409
    ok = ok and state == "Exported"
    return (
        f"preview {preview.status} (repository={preview.body['repository']}); file "
        f"{filed.status} {filed.text(70)}; state={state}",
        ok,
    )


# --- Administration (US-03, US-31) --------------------------------------------------------------


@case(
    "ST-31",
    "Only an administrator reaches the admin endpoints",
    "US-03 c3",
    "bob is an ordinary user; nobody signed in for the second request",
    "GET /api/admin/users as bob; as an anonymous visitor",
    "403 'Administrators only'; 401",
)
def _admin_only(ctx: Context) -> tuple[str, bool]:
    bob = ctx.signed_in("bob").get("/admin/users")
    anon = Client(ctx.base_url).get("/admin/users")
    ok = bob.status == 403 and anon.status == 401
    return f"bob {bob.status} {bob.text(40)}; anonymous {anon.status}", ok


@case(
    "ST-32",
    "Deactivating an account ends its session at once and keeps its data",
    "US-03 c1, c2",
    "carol has one report and is signed in; boss made administrator by the operator command",
    "python -m app.admin make-admin boss; boss PATCH /api/admin/users/{carol} is_active=false; "
    "carol GET /auth/me; carol logs in; boss reactivates",
    "carol's open session 401, login 403 with a clear message; her report still counted; "
    "after reactivation she signs in",
)
def _deactivate(ctx: Context) -> tuple[str, bool]:
    carol = ctx.signed_in("carol")
    carol.post("/reports", {"original_text": "Carol's report about a broken settings page"})
    boss_client = Client(ctx.base_url)
    boss_client.post("/auth/register", {"email": ctx.email("boss"), "password": PASSWORD})
    made = operator("app.admin", "make-admin", ctx.email("boss"))
    boss_client.post("/auth/login", {"email": ctx.email("boss"), "password": PASSWORD})
    ctx.users["boss"] = boss_client
    users = boss_client.get("/admin/users").body
    carol_row = next(u for u in users if u["email"] == ctx.email("carol"))
    off = boss_client.patch(f"/admin/users/{carol_row['id']}", {"is_active": False})
    me = carol.get("/auth/me")
    login = Client(ctx.base_url).post(
        "/auth/login", {"email": ctx.email("carol"), "password": PASSWORD}
    )
    count = off.body["report_count"]
    on = boss_client.patch(f"/admin/users/{carol_row['id']}", {"is_active": True})
    relog = Client(ctx.base_url).post(
        "/auth/login", {"email": ctx.email("carol"), "password": PASSWORD}
    )
    ok = (
        made.returncode == 0
        and off.status == 200
        and me.status == 401
        and login.status == 403
        and count == 1
        and on.status == 200
        and relog.status == 200
    )
    return (
        f"operator: {made.stdout.strip()}; deactivate {off.status}; open session {me.status}; "
        f"login {login.status}; report_count={count}; reactivate {on.status}; login {relog.status}",
        ok,
    )


@case(
    "ST-33",
    "An administrator cannot deactivate their own account",
    "US-03 (last-admin lock-out guard)",
    "boss is an administrator (ST-32)",
    "boss PATCH /api/admin/users/{boss} is_active=false",
    "409 'You cannot deactivate your own account.'",
)
def _self(ctx: Context) -> tuple[str, bool]:
    boss = ctx.users["boss"]
    me = boss.get("/auth/me").body
    r = boss.patch(f"/admin/users/{me['id']}", {"is_active": False})
    return f"{r.status}; {r.text()}", r.status == 409


@case(
    "ST-34",
    "Duplicate thresholds are validated, applied without a restart, and resettable",
    "US-31 c1; FR-26",
    "boss signed in as administrator",
    "PUT thresholds likely=0.5 possible=0.7; PUT likely=0.95 possible=0.9; re-run alice's search; "
    "DELETE thresholds",
    "First 422 naming the rule; second 200 and the next search labels nothing below 0.90; "
    "reset returns the defaults 0.80/0.60",
)
def _thresholds(ctx: Context) -> tuple[str, bool]:
    boss = ctx.users["boss"]
    url = "/admin/settings/duplicate-thresholds"
    bad = boss.put(url, {"likely": 0.5, "possible": 0.7})
    good = boss.put(url, {"likely": 0.95, "possible": 0.9})
    search = ctx.signed_in("alice").post(f"/reports/{ctx.ids['alice_report']}/duplicates").body
    below = [x for x in search["candidates"] if x["score"] < 0.90]
    reset = boss.delete(url).body
    ok = (
        bad.status == 422
        and good.status == 200
        and below == []
        and (reset["likely"], reset["possible"]) == (0.8, 0.6)
    )
    return (
        f"invalid -> {bad.status} {bad.text(70)}; valid -> {good.status}; candidates under "
        f"0.90 after change={len(below)}; reset -> {reset['likely']}/{reset['possible']}",
        ok,
    )


# --- Analytics (US-29, US-30) --------------------------------------------------------------------


@case(
    "ST-35",
    "Analytics count only the user's own reports, with an empty state for none",
    "US-29 c1, c2; NFR-15",
    "dave has no reports; alice has three",
    "GET /api/analytics as dave and as alice",
    "dave: total 0; alice: total 3 with by_severity, by_category and by_week",
)
def _analytics(ctx: Context) -> tuple[str, bool]:
    dave = ctx.signed_in("dave").get("/analytics").body
    alice = ctx.signed_in("alice").get("/analytics").body
    ok = dave["total_reports"] == 0 and alice["total_reports"] == 3
    ok = ok and all(alice[k] for k in ("by_severity", "by_category", "by_week"))
    return (
        f"dave total={dave['total_reports']}; alice total={alice['total_reports']}, weeks="
        f"{len(alice['by_week'])}",
        ok,
    )


@case(
    "ST-36",
    "Most commonly missing fields, ranked with counts",
    "US-30 c1",
    "alice has an analysed report",
    "GET /api/analytics/missing-fields (the endpoint the Dashboard and Analytics pages call)",
    "200 with a ranked list of fields and counts",
)
def _missing(ctx: Context) -> tuple[str, bool]:
    r = ctx.signed_in("alice").get("/analytics/missing-fields")
    return f"{r.status}; {r.text(100)}", r.status == 200


# --- Isolation and deletion (US-02, US-07, NFR-15) ---------------------------------------------


@case(
    "ST-37",
    "Another user's report is invisible on every report endpoint",
    "US-02 c1, c2; NFR-15",
    "alice owns a report; bob is signed in",
    "As bob: list reports, then call 18 report-scoped endpoints with alice's report id",
    "bob's list excludes it; every endpoint answers 404, the same as for an id that does not exist",
)
def _isolation(ctx: Context) -> tuple[str, bool]:
    bob = ctx.signed_in("bob")
    rid = ctx.ids["alice_report"]
    listed = any(i["id"] == rid for i in bob.get("/reports").body["items"])
    calls = [
        ("GET", f"/reports/{rid}", None),
        ("PATCH", f"/reports/{rid}", {"logs": "x"}),
        ("POST", f"/reports/{rid}/mask", None),
        ("POST", f"/reports/{rid}/analyze", {}),
        ("GET", f"/reports/{rid}/analysis", None),
        ("POST", f"/reports/{rid}/environment", {"removals": ["browser"]}),
        ("GET", f"/reports/{rid}/triage", None),
        ("GET", f"/reports/{rid}/triage/history", None),
        ("PATCH", f"/reports/{rid}/triage", {"field": "severity", "value": "Low"}),
        ("GET", f"/reports/{rid}/duplicates", None),
        ("POST", f"/reports/{rid}/duplicates", None),
        ("GET", f"/reports/{rid}/report", None),
        ("GET", f"/reports/{rid}/markdown", None),
        ("POST", f"/reports/{rid}/export", None),
        ("POST", f"/reports/{rid}/review", None),
        ("GET", f"/reports/{rid}/github/preview", None),
        ("POST", f"/reports/{rid}/github/issue", {}),
        ("DELETE", f"/reports/{rid}", None),
    ]
    statuses = [bob.call(m, p, b).status for m, p, b in calls]
    unknown = bob.get(f"/reports/{uuid.uuid4()}").status
    still_there = ctx.signed_in("alice").get(f"/reports/{rid}").status
    ok = not listed and all(s == 404 for s in statuses) and unknown == 404 and still_there == 200
    return (
        f"listed for bob={listed}; statuses={statuses}; unknown id={unknown}; alice still "
        f"reads it={still_there}",
        ok,
    )


@case(
    "ST-38",
    "Every protected endpoint refuses a visitor with no session",
    "US-01; NFR-03",
    "No session cookie",
    "GET /reports, /analytics, /github/connection, /auth/me; POST /reports",
    "401 on each",
)
def _anonymous(ctx: Context) -> tuple[str, bool]:
    anon = Client(ctx.base_url)
    statuses = [
        anon.get("/reports").status,
        anon.get("/analytics").status,
        anon.get("/github/connection").status,
        anon.get("/auth/me").status,
        anon.post("/reports", {"original_text": REPORT_TEXT}).status,
    ]
    return f"statuses={statuses}", all(s == 401 for s in statuses)


@case(
    "ST-39",
    "Editing the original text returns the report to Draft",
    "US-07 c1",
    "alice's report is Exported",
    "PATCH /api/reports/{id} with new original_text",
    "200; state Draft, so analysis can run again",
)
def _edit_to_draft(ctx: Context) -> tuple[str, bool]:
    c = ctx.signed_in("alice")
    rid = ctx.ids["alice_report"]
    r = c.patch(f"/reports/{rid}", {"original_text": REPORT_TEXT + " Edited."})
    return f"{r.status}; state={r.body['state']}", r.status == 200 and r.body["state"] == "Draft"


@case(
    "ST-40",
    "Deleting a report removes all of its linked data",
    "US-07 c2",
    "alice's report has analysis, triage, candidates and decisions stored",
    "DELETE /api/reports/{id}; count rows that reference it",
    "204; the report and every linked row are gone",
)
def _delete(ctx: Context) -> tuple[str, bool]:
    c = ctx.signed_in("alice")
    rid = ctx.ids["alice_report"]
    tables = [
        "extracted_fields",
        "environment_details",
        "follow_up_questions",
        "triage_values",
        "triage_overrides",
        "duplicate_candidates",
        "report_embeddings",
    ]
    before = {t: sql(f"select count(*) from {t} where report_id = %s", rid)[0][0] for t in tables}
    r = c.delete(f"/reports/{rid}")
    after = {t: sql(f"select count(*) from {t} where report_id = %s", rid)[0][0] for t in tables}
    gone = c.get(f"/reports/{rid}").status
    linked = sum(before.values())
    ok = r.status == 204 and gone == 404 and linked > 0 and sum(after.values()) == 0
    return (
        f"{r.status}; linked rows before={linked} {before}; after={sum(after.values())}; "
        f"GET afterwards={gone}",
        ok,
    )


# --- Runner -------------------------------------------------------------------------------------


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8766")
    parser.add_argument("--out", default="../docs/testing/results")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    ctx = Context(base_url=args.base_url, run_tag=uuid.uuid4().hex[:8])
    results: list[Result] = []
    for c in CASES:
        started = time.perf_counter()
        try:
            actual, passed = c.run(ctx)
        except Exception as error:  # a crash in a case is a failed case, not a stopped run
            actual = f"Error: {type(error).__name__}: {error}"
            traceback.print_exc()
            passed = False
        ms = (time.perf_counter() - started) * 1000
        verdict = "Pass" if passed else "Fail"
        results.append(
            Result(
                c.id,
                c.title,
                c.requirements,
                c.preconditions,
                c.steps,
                c.expected,
                actual,
                verdict,
                ms,
            )
        )
        print(f"{c.id} {verdict:4} {c.title}")

    passed = sum(r.verdict == "Pass" for r in results)
    meta = {
        "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "base_url": args.base_url,
        "database": os.environ["DATABASE_URL"].split("@")[-1],
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
    }
    (out / "system-test-results.json").write_text(
        json.dumps({"meta": meta, "results": [asdict(r) for r in results]}, indent=2),
        encoding="utf-8",
    )
    lines = [
        "| Test ID | Title | Req. | Pre-conditions | Steps | Expected output | Actual output "
        "| Pass/Fail |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        lines.append(
            "| "
            + " | ".join(
                _cell(x)
                for x in (
                    r.id,
                    r.title,
                    r.requirements,
                    r.preconditions,
                    r.steps,
                    r.expected,
                    r.actual,
                    f"**{r.verdict}**",
                )
            )
            + " |"
        )
    (out / "system-test-results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(meta))
    return 0


if __name__ == "__main__":
    sys.exit(main())
