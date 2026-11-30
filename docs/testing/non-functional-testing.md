# Non-Functional Testing (NFR) Report

**Project:** Bug Reproduction & Triage Assistant
**Run date:** 30 November 2026
**Scope:** Security (Argon2, JWT, Fernet, masking, injection), performance, and per-user data isolation, plus a verdict for every NFR in the requirements report.

All figures below were measured on a live server by [`backend/system_tests/run_nfr_checks.py`](../../backend/system_tests/run_nfr_checks.py). The raw output is [`results/nfr-results.json`](results/nfr-results.json).

The environment is the same as for system testing: uvicorn with 1 worker, PostgreSQL 16 + pgvector in Docker, the real embedding model, and no language-model key, on a Windows 11 laptop with 12 logical CPUs. The numbers are from the run made **after** DEF-01 to DEF-03 were fixed. An earlier run, made while mutation testing kept all 12 CPUs busy, is kept as [`results/nfr-results.before-fix.json`](results/nfr-results.before-fix.json) and is quoted where it shows behaviour under load.

---

## 1. Summary

| NFR | Requirement (abridged) | Verdict | Key evidence |
|---|---|---|---|
| NFR-01 | Analysis of ≤2,000 chars under 5 s for 95% of requests | **Not verified** | Needs a live Gemini key. The server's own pipeline measured p95 **117 ms**. Risk: the model timeout (10 s) plus one retry allows ~20 s in the worst case (§3.3). |
| NFR-02 | Duplicate search over 100 issues under 2 s | **Pass** | p95 **225 ms** at 120 issues and at 1,000 issues. Under full CPU load: p95 518 ms / 570 ms. |
| NFR-03 | Salted bcrypt/argon2 hashes; sessions ≤ 60 min | **Pass** | argon2id (m=64 MiB, t=3, p=4), unique salt per hash; JWT lifetime exactly 3,600 s; forged, expired and unsigned tokens refused |
| NFR-04 | GitHub tokens encrypted at rest, never returned or logged | **Pass** | Fernet ciphertext only; no response carries the token; 0 occurrences in the server log |
| NFR-05 | Secrets masked before storage and before any model | **Partial** | Masked before anything reaches the model (Pass). The *original* text is stored unmasked by design (§2.5). |
| NFR-06 | GitHub down: everything else works, draft not lost | **Pass** | GitHub failures return 502/503 and leave the draft intact (automated tests; ST-30) |
| NFR-07 | First-time user finishes within 3 minutes (5 users) | **Not verified** | Needs a usability session with 5 people; not part of automated testing |
| NFR-08 | Every triage suggestion and duplicate shown with its reason | **Pass** | Triage reasons (ST-19). Duplicate explanations (ST-24) pass after the DEF-02 fix; they failed before it. |
| NFR-09 | Accurate extraction and similarity | **Not verified** | Needs a labelled dataset and a live model |
| NFR-10 | Modular, documented, maintainable code | **Pass** (indicators) | 100% line+branch (backend) and 100% statement/branch/function/line (frontend) coverage; lint-clean; [mutation score 84.0%](mutation-testing.md) |
| NFR-11 | Deployable on different OSes via containers | **Pass** | Backend suite passed on Windows **and** in a Linux container (`python:3.12-slim`); database in Docker |
| NFR-12 | Usable when external services are unavailable | **Pass** | No model key: analysis falls back, 200 OK (ST-16); no GitHub: Markdown export still works (ST-28) |
| NFR-15* | Per-user data isolation | **Pass** | 20 of 20 report endpoints return 404 to another user, with a body identical to a non-existent id (§4) |
| NFR-19* | Generated report returns quickly (no model, no search) | **Pass** | `GET /report` p95 **43 ms** |

\* NFR-15 and NFR-19 are cited by US-02 and US-08 and throughout the code, but are not listed in Table 6 of the requirements report. They are reported here because the stories depend on them.

## 2. Security

### 2.1 Password storage (NFR-03, US-01 c4)

| Check | Result |
|---|---|
| Algorithm stored in the hash | `argon2id`, version `v=19` |
| Cost parameters | `m=65536` (64 MiB memory), `t=3` iterations, `p=4` lanes. These are the argon2-cffi 25.1 defaults, and match the second recommended option of RFC 9106 (t=3, p=4, 64 MiB). |
| Stored value | 97 characters, e.g. `$argon2id$v=19$m=65536,t=3,p=4$9wn0djw5B...` (redacted) |
| Plain password anywhere in the stored hash | **No** |
| Two accounts, same password: same hash? | **No**. Each hash has its own random salt, so equal passwords cannot be spotted in the database. |
| Cost of one login | p50 **64 ms** (20 logins). This is deliberate: it slows brute force while users barely notice. |
| Wrong-password message | Identical for a wrong password and an unknown email (ST-05). Deactivation is revealed only *after* the correct password (`test_a_wrong_password_on_a_deactivated_account_reveals_nothing`). |
| Malformed stored hash | Treated as "wrong password", never as an error (`test_a_malformed_stored_hash_is_false_not_an_exception`) |

### 2.2 Session token (NFR-03)

| Check | Result |
|---|---|
| Token type and algorithm | JWT, `alg: HS256` |
| Claims | `sub` (the user id), `iat`, `exp`. Nothing else, so no personal data rides in the cookie. |
| Lifetime | `exp − iat` = **3,600 s (60 min)**, the NFR-03 maximum |
| Cookie flags | `HttpOnly` (JavaScript cannot read it, so XSS cannot steal it), `SameSite=Lax` (blocks cross-site POSTs, i.e. CSRF), `Path=/`, `Max-Age=3600`. `Secure` is switched on by `COOKIE_SECURE=true` in production (HTTPS). This run used plain HTTP, so it was off. |

**Forged-token attempts** (each sent as the session cookie to `GET /api/auth/me`):

| Attempt | Status |
|---|---|
| The genuine token (control) | 200 |
| Signature tampered (one character changed) | **401** |
| Signed with a different secret | **401** |
| Correctly signed but expired one minute ago | **401** |
| `alg: none`, unsigned | **401** |

A deactivated user's *still valid* token is also refused at once, because every request re-reads the account (ST-32).

### 2.3 Third-party secret encryption (NFR-04, US-26 c3)

Checked on `app.security.encrypt_secret`, the function the GitHub router uses, with the server's own key:

| Check | Result |
|---|---|
| Scheme | Fernet (AES-128-CBC + HMAC-SHA256, from `cryptography` 50.0.2) |
| Ciphertext | starts with `gAAAAA` (Fernet version byte + timestamp), 120 characters for a 30-character token |
| Plain token inside the ciphertext | **No** |
| Same token encrypted twice | **Different ciphertexts** (random IV), so equal tokens cannot be matched in the database |
| Decrypts back to the original | Yes |
| Columns of `github_connections` | `id, user_id, encrypted_token, login, repository, created_at, updated_at`. There is no plain-token column. |
| Token in any API response | Never: `test_the_token_is_never_sent_back_to_the_browser` checks all six GitHub responses. No response schema has a token field. |
| Token in the server log | **0** occurrences in either run's server log (1,044 and 936 lines), after ST-29 submitted a token each time |
| Wrong or missing key | Missing → GitHub integration switched off (503). Key changed → "connect again" (409). No crash and no partial decryption (`test_a_server_whose_key_was_removed_is_503`, `test_a_token_saved_under_an_old_key_asks_to_connect_again`). |

### 2.4 Injection and input handling

| Check | Result |
|---|---|
| Search with `' OR 1=1 --` | 200, **0** matches. SQLAlchemy sends it as a bound parameter, never as SQL. |
| Search with a lone `%` | **0** matches. `%` and `_` are escaped, so they match only themselves (`_escape_like`). |
| Oversized input | Report text > 10,000 chars, logs > 50,000 chars, password < 8 chars: all refused with 422 before reaching the database (ST-02, ST-10, ST-12). The database repeats the text-length rule as a `CHECK` constraint. |
| Prompt injection | 10 adversarial reports exist in `tests/prompts/test_injection.py`. They need a live key and were **skipped** in this run. Structurally, the report is sent as a separate message, never spliced into the system prompt (`test_report_text_placeholder_is_never_interpolated_into_the_prompt`). |

### 2.5 Masking of secrets (NFR-05, US-32)

The report in ST-15 contained an email, a `password:` value and an `sk-` API key:

- Detected types: `api_key`, `email`, `password` (all three).
- Secrets left in the masked copy: **none**.
- What the model receives is the masked copy only: `test_the_email_in_the_report_is_masked_before_extraction_sees_it` and `test_a_secret_in_the_logs_field_is_masked_too` capture exactly what is passed to the model.

**Why Partial.** NFR-05 says secrets are masked "before storage". But US-04 c3 requires the original text to be "saved unchanged", and US-32 c5 says "the original remains visible to the owner". The implementation follows the two stories. The owner's original is stored as written, behind the per-user access rule (§4). Everything derived from it, and everything sent to a model, is masked. This conflict in the requirements should be resolved in the next revision of the report.

## 3. Performance

### 3.1 Response times of the main endpoints

Sequential requests from one signed-in user. Milliseconds, measured at the client, so they include HTTP and JSON.

| Endpoint | n | p50 | p95 | max |
|---|---:|---:|---:|---:|
| `POST /auth/login` (argon2 verify) | 20 | 64.2 | 77.6 | 78.4 |
| `GET /auth/me` | 50 | 5.8 | 24.5 | 32.1 |
| `POST /reports` (create) | 20 | 12.4 | 34.4 | 37.8 |
| `GET /reports` (history list) | 50 | 5.9 | 28.4 | 32.4 |
| `POST /reports/{id}/mask` | 50 | 5.6 | 26.7 | 31.4 |
| `POST /reports/{id}/analyze` (pipeline, model fallback) | 20 | 110.4 | 116.5 | 144.2 |
| `GET /reports/{id}/triage` | 50 | 7.7 | 28.6 | 33.4 |
| `POST /reports/{id}/duplicates`, 120 issues | 30 | 97.8 | **225.2** | 226.0 |
| `POST /reports/{id}/duplicates`, 1,000 issues | 30 | 99.0 | **225.1** | 226.4 |
| `GET /reports/{id}/report` (NFR-19) | 50 | 27.0 | **42.7** | 47.3 |
| `GET /reports/{id}/markdown` | 50 | 25.9 | 39.8 | 54.1 |
| `GET /analytics` | 50 | 7.7 | 27.5 | 31.7 |

### 3.2 NFR-02: duplicate search

- Limit: under **2,000 ms** over 100 stored issues.
- Measured: p95 **225 ms** over 120 issues, which is 11% of the limit.
- At **1,000** issues (8× the corpus) p95 was also **225 ms**. The distance itself is computed inside PostgreSQL by pgvector's `<=>` operator, not in Python, so corpus size barely shows at this scale. How the time splits between embedding the report and querying was not measured separately.
- **Under load.** In the earlier run, all 12 CPUs were busy with mutation testing. p95 was 518 ms (120 issues) and 570 ms (1,000 issues), still under a third of the limit.
- Importing 880 more issues, including computing their embeddings, took **4.1 s** (11.0 s under load).
- The API test `test_search_over_100_stored_issues_returns_in_under_2_seconds` repeats the check on every CI run.

### 3.3 NFR-01: analysis time (not verified)

The language-model call could not be timed without a key. What *was* measured: the server's own work around the call (masking, verification, storing fields, triage, questions) is p95 **117 ms**. That leaves the model about 4.9 s of the 5 s budget.

**Risk found while reviewing this NFR:** `TIMEOUT_SECONDS = 10` in `app/analysis/client.py`, because the Gemini SDK rejects anything lower. After a failed or malformed reply, `extract` retries once. A model that hangs could therefore hold one request for about **20 s** before the fallback answers, which is four times the NFR-01 limit. The code comments already record the 10 s floor as a deviation. The retry doubles it, and this should be raised with the team.

### 3.4 Concurrent load

20 signed-in users at once, each listing their reports 10 times (200 requests, 1 uvicorn worker):

| Measure | Result | Under full CPU load (earlier run) |
|---|---|---|
| Errors | **0** of 200 | 0 of 200 |
| Wall time | 0.86 s | 1.77 s |
| Throughput | **233 requests/s** | 112.8 requests/s |
| Latency p50 / p95 / max | 76.5 / 153.2 / 175.2 ms | 158.4 / 281.9 / 359.8 ms |

Production would run more than one worker. These single-worker figures are a lower bound.

## 4. Per-user data isolation (NFR-15, US-02)

**Method.** User A created a report, analysed it and ran a duplicate search. User B, signed in separately, called every report-scoped endpoint with A's report id. B then called each one again with a random id that does not exist.

**Expected.** Every call answers **404**. A **403** would confirm that the id exists, which is the leak NFR-15 forbids. The response body must be byte-for-byte the same as for a non-existent id, so nothing can be learned from it.

| Endpoint | B → A's report | B → non-existent id | Same body |
|---|:-:|:-:|:-:|
| `GET /api/reports/{id}` | 404 | 404 | Yes |
| `PATCH /api/reports/{id}` | 404 | 404 | Yes |
| `DELETE /api/reports/{id}` | 404 | 404 | Yes |
| `POST /api/reports/{id}/mask` | 404 | 404 | Yes |
| `POST /api/reports/{id}/analyze` | 404 | 404 | Yes |
| `GET /api/reports/{id}/analysis` | 404 | 404 | Yes |
| `POST /api/reports/{id}/environment` | 404 | 404 | Yes |
| `GET /api/reports/{id}/triage` | 404 | 404 | Yes |
| `GET /api/reports/{id}/triage/history` (added by the DEF-01 fix) | 404 | 404 | Yes |
| `PATCH /api/reports/{id}/triage` | 404 | 404 | Yes |
| `GET /api/reports/{id}/duplicates` | 404 | 404 | Yes |
| `POST /api/reports/{id}/duplicates` | 404 | 404 | Yes |
| `GET /api/reports/{id}/report` | 404 | 404 | Yes |
| `PATCH /api/reports/{id}/report` | 404 | 404 | Yes |
| `DELETE /api/reports/{id}/report/fields/summary` | 404 | 404 | Yes |
| `GET /api/reports/{id}/markdown` | 404 | 404 | Yes |
| `POST /api/reports/{id}/export` | 404 | 404 | Yes |
| `POST /api/reports/{id}/review` | 404 | 404 | Yes |
| `GET /api/reports/{id}/github/preview` | 404 | 404 | Yes |
| `POST /api/reports/{id}/github/issue` | 404 | 404 | Yes |

**Indirect leaks checked:**

| Check | Result |
|---|---|
| A's report appears in B's history list | **No** |
| B files a report with **identical** text and searches for duplicates: is A's report offered as a candidate? | **No**. B saw 5 candidates, all from the shared corpus and none of them A's report. The owner filter is inside the SQL query itself. |
| B's analytics or missing-field counts include A's reports | **No** (ST-35, `test_another_users_reports_never_count` for both endpoints) |
| An **administrator** reads A's report by id | **404**. Administrators manage accounts, not content. The admin user list shows only a report *count*. |
| A can still read the report after all of B's attempts (including B's `DELETE`) | Yes (200) |

**Verdict: Pass.** 20/20 endpoints, plus all indirect channels.

## 5. Not covered, and why

| Item | Reason |
|---|---|
| NFR-01 model latency, NFR-09 accuracy, prompt-injection run | Need a live Gemini key and, for accuracy, a labelled set of reports |
| NFR-07 usability | Needs five first-time users and a stopwatch; to be done as a moderated session |
| HTTPS / `Secure` cookie | Test ran on plain HTTP. In production `COOKIE_SECURE=true` and the hosting platform terminates TLS. |
| Rate limiting of login attempts | Not a stated requirement and not implemented. Argon2's cost slows guessing but does not stop it. Recommended as future work. |

## 6. How to reproduce

With the system-test server running and its environment variables set (see [System and Acceptance Testing §6](system-and-acceptance-testing.md#6-how-to-reproduce)), and after `run_system_tests.py` has imported the 120-issue corpus:

```bash
cd backend
python system_tests/run_nfr_checks.py --base-url http://127.0.0.1:8766 --out ../docs/testing/results
```
