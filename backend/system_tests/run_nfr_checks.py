"""Non-functional verification against a live server: security (password
hashing, session tokens, cookie flags, secret encryption, injection),
performance (latency percentiles, NFR-02, concurrent load) and per-user
data isolation (NFR-15). Writes nfr-results.json to --out.

    python system_tests/run_nfr_checks.py --base-url http://127.0.0.1:8766 \
        --out ../docs/testing/results

Needs the same environment as the server (DATABASE_URL, JWT_SECRET_KEY,
TOKEN_ENCRYPTION_KEY), because some checks are made as the operator: reading
what the database stored, and signing a token with the server's own key to
prove an expired one is refused. The duplicate-search timings assume the
120-issue corpus imported by run_system_tests.py (ST-22) is present.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

import jwt

# Run as a script from backend/, so make backend/ importable for the package.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from system_tests.run_system_tests import (  # noqa: E402
    PASSWORD,
    REPORT_TEXT,
    Client,
    operator,
    sql,
)

RUNS = 50


def percentiles(samples: list[float]) -> dict[str, float]:
    ordered = sorted(samples)

    def pick(p: float) -> float:
        return round(ordered[min(len(ordered) - 1, int(round(p * (len(ordered) - 1))))], 1)

    return {
        "n": len(samples),
        "min": round(ordered[0], 1),
        "p50": pick(0.50),
        "p95": pick(0.95),
        "max": round(ordered[-1], 1),
        "mean": round(statistics.fmean(samples), 1),
    }


def user(base: str, tag: str, name: str) -> tuple[Client, str]:
    email = f"{name}.{tag}@example.com"
    client = Client(base)
    client.post("/auth/register", {"email": email, "password": PASSWORD})
    client.post("/auth/login", {"email": email, "password": PASSWORD})
    return client, email


def b64json(segment: str) -> dict:
    return json.loads(base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4)))


# --- Security ------------------------------------------------------------------


def security(base: str, tag: str) -> dict:
    out: dict = {}

    # Password hashing (NFR-03): what is stored, and that it is salted.
    a, a_email = user(base, tag, "hash-a")
    b, b_email = user(base, tag, "hash-b")
    ha = sql("select password_hash from users where email = %s", a_email)[0][0]
    hb = sql("select password_hash from users where email = %s", b_email)[0][0]
    params = ha.split("$")[3]
    out["password_hash"] = {
        "algorithm_prefix": ha.split("$")[1],
        "version": ha.split("$")[2],
        "parameters": params,
        "hash_length_chars": len(ha),
        "plaintext_in_hash": PASSWORD in ha,
        "same_password_same_hash": ha == hb,
        "example_redacted": ha[:40] + "...",
    }
    started = time.perf_counter()
    for _ in range(10):
        Client(base).post("/auth/login", {"email": a_email, "password": PASSWORD})
    out["password_hash"]["login_mean_ms_10_runs"] = round((time.perf_counter() - started) * 100, 1)

    # Session token (NFR-03): what the cookie carries and how long it lasts.
    login = Client(base)
    response = login.post("/auth/login", {"email": a_email, "password": PASSWORD})
    cookie_header = next(h for h in response.headers["set-cookie"] if h.startswith("session="))
    token = login.cookie()
    header, payload, _signature = token.split(".")
    claims = b64json(payload)
    out["session_token"] = {
        "header": b64json(header),
        "claims_present": sorted(claims),
        "lifetime_seconds": claims["exp"] - claims["iat"],
        "sub_is_user_id": claims["sub"] == a.get("/auth/me").body["id"],
        "cookie_flags": [p.strip() for p in cookie_header.split(";")[1:]],
    }

    # Tampered, foreign-key and expired tokens must all be refused.
    def status_with(forged: str) -> int:
        request_client = Client(base)
        request_client.opener.addheaders = [("Cookie", f"session={forged}")]
        return request_client.get("/auth/me").status

    flipped = token[:-2] + ("A" if token[-2] != "A" else "B") + token[-1]
    foreign = jwt.encode(
        {"sub": claims["sub"], "exp": datetime.now(UTC) + timedelta(minutes=5)},
        "an-attacker-key-that-is-not-the-servers",
        algorithm="HS256",
    )
    expired = jwt.encode(
        {
            "sub": claims["sub"],
            "iat": datetime.now(UTC) - timedelta(minutes=61),
            "exp": datetime.now(UTC) - timedelta(minutes=1),
        },
        os.environ["JWT_SECRET_KEY"],
        algorithm="HS256",
    )
    unsigned = (
        base64.urlsafe_b64encode(b'{"alg":"none","typ":"JWT"}').decode().rstrip("=")
        + "."
        + payload
        + "."
    )
    out["forged_tokens"] = {
        "valid_token": status_with(token),
        "signature_tampered": status_with(flipped),
        "signed_with_another_key": status_with(foreign),
        "expired_one_minute_ago": status_with(expired),
        "alg_none_unsigned": status_with(unsigned),
    }

    # Third-party secrets at rest (NFR-04), checked on the same module the
    # GitHub router calls, with the server's key.
    probe = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import json; from app.security import encrypt_secret, decrypt_secret\n"
                "t='github_pat_example_0123456789'\n"
                "c1=encrypt_secret(t); c2=encrypt_secret(t)\n"
                "print(json.dumps({'ciphertext_prefix': c1[:6], 'ciphertext_length': len(c1),"
                " 'plaintext_in_ciphertext': t in c1, 'two_encryptions_differ': c1 != c2,"
                " 'round_trip_ok': decrypt_secret(c1) == t}))"
            ),
        ],
        cwd=Path(__file__).resolve().parent.parent,
        capture_output=True,
        text=True,
    )
    out["token_encryption"] = json.loads(probe.stdout or "{}") or {"error": probe.stderr[-300:]}
    out["github_connection_columns"] = [
        r[0]
        for r in sql(
            "select column_name from information_schema.columns "
            "where table_name = 'github_connections' order by ordinal_position"
        )
    ]

    # Injection and wildcard handling in search.
    a.post("/reports", {"original_text": "Plain report about the settings page layout"})
    injected = a.get("/reports?search=%27%20OR%201%3D1%20--")
    wildcard = a.get("/reports?search=%25")
    out["search_injection"] = {
        "sql_injection_status": injected.status,
        "sql_injection_hits": len(injected.body["items"]),
        "percent_wildcard_hits": len(wildcard.body["items"]),
    }

    # Masking before anything leaves the system (NFR-05).
    r = a.post("/reports", {"original_text": REPORT_TEXT})
    masked = a.post(f"/reports/{r.body['id']}/mask").body
    out["masking"] = {
        "detected_types": sorted({i["type"] for i in masked["items"]}),
        "secrets_left_in_masked_copy": [
            s
            for s in ("jane.doe@example.com", "hunter2", "sk-abc123def456ghi789jkl")
            if s in masked["masked_text"]
        ],
    }
    return out


# --- Performance ------------------------------------------------------------------


def performance(base: str, tag: str) -> dict:
    out: dict = {}
    c, email = user(base, tag, "perf")
    rid = c.post("/reports", {"original_text": REPORT_TEXT}).body["id"]
    c.post(f"/reports/{rid}/analyze", {})
    c.post(f"/reports/{rid}/duplicates")  # warm the embedding model

    def timed(method: str, path: str, body=None, runs: int = RUNS) -> dict:
        samples = []
        for _ in range(runs):
            r = c.call(method, path, body)
            assert r.status < 400, (path, r.status, r.body)
            samples.append(r.elapsed_ms)
        return percentiles(samples)

    corpus = sql("select count(*) from corpus_issues")[0][0]
    out["corpus_size_for_search"] = corpus
    out["endpoints_ms"] = {
        "POST /auth/login (argon2 verify)": percentiles(
            [
                Client(base).post("/auth/login", {"email": email, "password": PASSWORD}).elapsed_ms
                for _ in range(20)
            ]
        ),
        "GET /auth/me": timed("GET", "/auth/me"),
        "POST /reports (create)": timed("POST", "/reports", {"original_text": REPORT_TEXT}, 20),
        "GET /reports (list)": timed("GET", "/reports"),
        "POST /reports/{id}/mask": timed("POST", f"/reports/{rid}/mask"),
        "POST /reports/{id}/analyze (pipeline, model fallback)": timed(
            "POST", f"/reports/{rid}/analyze", {}, 20
        ),
        "GET /reports/{id}/triage": timed("GET", f"/reports/{rid}/triage"),
        f"POST /reports/{{id}}/duplicates ({corpus} issues)": timed(
            "POST", f"/reports/{rid}/duplicates", None, 30
        ),
        "GET /reports/{id}/report (NFR-19)": timed("GET", f"/reports/{rid}/report"),
        "GET /reports/{id}/markdown": timed("GET", f"/reports/{rid}/markdown"),
        "GET /analytics": timed("GET", "/analytics"),
    }

    # Duplicate search at ten times the NFR-02 corpus size.
    rows = [
        {
            "id": f"perf/{tag}#{n}",
            "title": f"Performance corpus issue {n} about module {n % 37}",
            "body": f"Issue {n}: the {['login', 'checkout', 'search', 'upload'][n % 4]} page "
            f"fails with error code {n % 11} on build {n}.",
            "url": f"https://github.com/perf/corpus/issues/{n}",
        }
        for n in range(1000 - corpus)
    ]
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(rows, f)
    started = time.perf_counter()
    done = operator("app.corpus.cli", "import", f.name)
    out["import_1000_seconds"] = round(time.perf_counter() - started, 1)
    out["import_1000_output"] = done.stdout.strip()
    big = sql("select count(*) from corpus_issues")[0][0]
    out[f"POST /reports/{{id}}/duplicates ({big} issues)"] = timed(
        "POST", f"/reports/{rid}/duplicates", None, 30
    )

    # Concurrency: 20 signed-in users, 10 requests each, all at once.
    users = [user(base, tag, f"load{n}")[0] for n in range(20)]
    for u in users:
        u.post("/reports", {"original_text": REPORT_TEXT})

    def burst(u: Client) -> list[tuple[int, float]]:
        return [(r.status, r.elapsed_ms) for r in (u.get("/reports") for _ in range(10))]

    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=20) as pool:
        results = [x for batch in pool.map(burst, users) for x in batch]
    wall = time.perf_counter() - started
    out["concurrent_get_reports"] = {
        "users": 20,
        "requests": len(results),
        "errors": sum(1 for s, _ in results if s >= 400),
        "wall_seconds": round(wall, 2),
        "throughput_rps": round(len(results) / wall, 1),
        "latency_ms": percentiles([ms for _, ms in results]),
    }
    return out


# --- Isolation ----------------------------------------------------------------------


def isolation(base: str, tag: str) -> dict:
    owner, _ = user(base, tag, "owner")
    other, _ = user(base, tag, "intruder")
    rid = owner.post("/reports", {"original_text": REPORT_TEXT}).body["id"]
    owner.post(f"/reports/{rid}/analyze", {})
    owner.post(f"/reports/{rid}/duplicates")
    ghost = str(uuid.uuid4())

    endpoints = [
        ("GET", "/reports/{id}", None),
        ("PATCH", "/reports/{id}", {"logs": "x"}),
        ("DELETE", "/reports/{id}", None),
        ("POST", "/reports/{id}/mask", None),
        ("POST", "/reports/{id}/analyze", {}),
        ("GET", "/reports/{id}/analysis", None),
        ("POST", "/reports/{id}/environment", {"removals": ["browser"]}),
        ("GET", "/reports/{id}/triage", None),
        ("GET", "/reports/{id}/triage/history", None),
        ("PATCH", "/reports/{id}/triage", {"field": "severity", "value": "Low"}),
        ("GET", "/reports/{id}/duplicates", None),
        ("POST", "/reports/{id}/duplicates", None),
        ("GET", "/reports/{id}/report", None),
        ("PATCH", "/reports/{id}/report", {"field": "summary", "text": "x"}),
        ("DELETE", "/reports/{id}/report/fields/summary", None),
        ("GET", "/reports/{id}/markdown", None),
        ("POST", "/reports/{id}/export", None),
        ("POST", "/reports/{id}/review", None),
        ("GET", "/reports/{id}/github/preview", None),
        ("POST", "/reports/{id}/github/issue", {}),
    ]
    matrix = []
    for method, path, body in endpoints:
        theirs = other.call(method, path.format(id=rid), body)
        missing = other.call(method, path.format(id=ghost), body)
        matrix.append(
            {
                "endpoint": f"{method} /api{path}",
                "other_users_report": theirs.status,
                "nonexistent_id": missing.status,
                "same_body_as_nonexistent": theirs.body == missing.body,
            }
        )

    # The intruder files an identical report: the owner's must never be a candidate.
    own = other.post("/reports", {"original_text": REPORT_TEXT}).body["id"]
    other.post(f"/reports/{own}/analyze", {})
    found = other.post(f"/reports/{own}/duplicates").body["candidates"]
    leaked = [c for c in found if c["source"] == "report"]

    boss, boss_email = user(base, tag, "isoadmin")
    operator("app.admin", "make-admin", boss_email)
    admin_read = boss.get(f"/reports/{rid}").status
    return {
        "matrix": matrix,
        "listed_for_other_user": any(i["id"] == rid for i in other.get("/reports").body["items"]),
        "owner_report_offered_as_candidate_to_other_user": len(leaked),
        "candidates_seen_by_other_user": len(found),
        "administrator_reading_a_users_report": admin_read,
        "owner_still_reads_it": owner.get(f"/reports/{rid}").status,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8766")
    parser.add_argument("--out", default="../docs/testing/results")
    args = parser.parse_args()
    tag = uuid.uuid4().hex[:8]
    result = {
        "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "machine": {
            "os": platform.platform(),
            "python": platform.python_version(),
            "cpu_count": os.cpu_count(),
            "server": f"{args.base_url} (uvicorn, 1 worker)",
            "database": "PostgreSQL 16 + pgvector 0.8 in Docker",
        },
        "security": security(args.base_url, tag),
        "isolation": isolation(args.base_url, tag),
        "performance": performance(args.base_url, tag),
    }
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "nfr-results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
