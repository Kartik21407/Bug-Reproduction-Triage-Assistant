# Testing: Overview and Results

**Project:** Bug Reproduction & Triage Assistant
**Run date:** 1 December 2026 (unit and GUI tests re-run on 3 December 2026)

This folder holds the project's testing deliverables. Every figure in them comes from an actual run, and the raw outputs are in [`results/`](results/).

| Deliverable | Document | Headline result |
|---|---|---|
| Unit testing (white box) and code coverage | this page, §2 | Backend **629** tests, frontend **261** tests, all passing. **100%** coverage on every measure. |
| Mutation testing | [mutation-testing.md](mutation-testing.md) | 3,552 mutants, score **84.0%** (90.7% excluding message-wording mutants); every survivor categorised |
| System testing (black box) | [system-and-acceptance-testing.md](system-and-acceptance-testing.md) §3 | **40 / 40** passed (37 / 40 before 3 defects were fixed) |
| Acceptance testing | [system-and-acceptance-testing.md](system-and-acceptance-testing.md) §4 | 105 criteria: **98 Pass, 7 Partial, 0 Fail** |
| GUI testing | [gui-testing.md](gui-testing.md) | **261 / 261** passed across 30 suites |
| Non-functional testing | [non-functional-testing.md](non-functional-testing.md) | Security and isolation **Pass**; NFR-02 p95 **225 ms** (limit 2,000 ms) |

## 1. Test levels

```
                 ┌─────────────────────────────────────────────┐
 Acceptance      │ 105 story criteria ← linked to tests below   │
                 ├─────────────────────────────────────────────┤
 System          │ 40 black-box cases, live server + PostgreSQL │
 Non-functional  │ security, performance, isolation (live)      │
                 ├─────────────────────────────────────────────┤
 Integration/API │ pytest + FastAPI TestClient, real SQLite DB  │
 GUI             │ Vitest + React Testing Library, jsdom        │
                 ├─────────────────────────────────────────────┤
 Unit            │ pure functions: masking, verification,       │
                 │ triage rules, template, Markdown, store ...   │
                 ├─────────────────────────────────────────────┤
 Mutation        │ mutmut: do the unit/API tests catch bugs?     │
                 └─────────────────────────────────────────────┘
```

## 2. Unit testing and coverage (white box)

| | Backend | Frontend |
|---|---|---|
| Framework | pytest 9.1.1, pytest-cov 7.1.0, FastAPI `TestClient` | Vitest 2.1.9, React Testing Library 16.3.3, @vitest/coverage-v8 2.1.9 |
| Tests | 629 passed, 11 skipped | 261 passed |
| Line coverage | **100%** (2,484 / 2,484 statements) | **100%** (4,084 / 4,084) |
| Branch coverage | **100%** (528 / 528) | **100%** (1,059 / 1,059) |
| Function coverage | — | **100%** (311 / 311) |
| Enforced | `fail_under = 100` in `backend/pyproject.toml`; CI runs `pytest --cov` | `thresholds: 100` in `frontend/vitest.config.ts`; CI runs `npm run test:coverage` |
| Command | `cd backend && pytest --cov` | `cd frontend && npm run test:coverage` |

The 11 skipped tests call the real Gemini API to check prompt-injection resistance. They cost money per run and give non-deterministic answers, so they run only with `RUN_LIVE_GEMINI_TESTS=1`.

**How white-box coverage was reached.** Every uncovered line and every untaken branch (`if` without `else`, `??`, early `return`) got a test that drives execution through it. Only the boundaries to the outside world are replaced with small fakes: GitHub's HTTP API, the Gemini SDK, the embedding model, `urlopen`, the background thread and the PostgreSQL session. The project's own code always runs for real. Each test is named after the behaviour it checks, not the line it reaches. Examples:
- `test_a_confirm_that_loses_the_race_returns_the_winners_issue` covers the race between two Confirm clicks.
- `test_a_rate_limit_carries_when_it_lifts` covers GitHub's reset header.
- `test_distances_become_similarity_scores_from_both_sources` covers the PostgreSQL-only search path.

**Exclusions.** The backend has none. The frontend has two lines marked `/* v8 ignore next */`, each a type-narrowing guard behind a button that is disabled or not shown in that state. The comment beside each says why it cannot run.

**Defects found while reaching 100%** (both fixed):
1. With `GEMINI_API_KEY` unset, `POST /analyze` returned **500**, because the Gemini client was built outside the fallback's `try`. It now falls back to an all-Missing analysis (NFR-12). Regression tests were added.
2. On the generated-report page, a failed save or reset left an **unhandled promise rejection**. It is now caught, and the editor stays open so typed text is not lost.

A third problem was found while verifying the build: `npm run build` failed type-checking because vitest's own copy of Vite clashed with the app's Vite 6. This would have broken deployment. Test settings moved to `frontend/vitest.config.ts`.

**Fixed on 2–3 December 2026 after a review of masking and registration.** Each fix has tests that failed before it and pass after it:
1. **Secrets in the logs reached the GitHub issue.** Masking was applied only to what is sent to Gemini. The generated report, and so the Markdown copy and the GitHub issue, showed the logs as submitted. The logs are now masked there too. With no extracted title, the issue title is the masked report text, not the raw text. A value masked by hand is now masked in the logs as well.
2. **Easily guessed passwords were accepted.** Only the 8-character minimum was checked, so `12345678` was accepted. Registration now also refuses the most common passwords, repeated or straight runs such as `aaaaaaaa`, and passwords containing the email's name part (`backend/app/password_policy.py`, mirrored in the form). Existing accounts can still sign in.

## 3. Defects found by system testing (all fixed)

| ID | Story | Summary | Found by | Status |
|---|---|---|---|---|
| DEF-01 | US-18 | No `GET /api/reports/{id}/triage/history` endpoint, so the change log page could not load | System test ST-21 | **Fixed**, ST-21 passes |
| DEF-02 | US-22, NFR-08 | `explanation` was computed but missing from `DuplicateCandidateRead`, so "why similar" never reached the page | System test ST-24 | **Fixed**, ST-24 passes |
| DEF-03 | US-30 | No `GET /api/analytics/missing-fields` endpoint, so the missing-fields list could not load | System test ST-36 | **Fixed**, ST-36 passes |

Cause, fix and re-test: [system-and-acceptance-testing.md §5](system-and-acceptance-testing.md#5-defects-found-and-fixed). No defect is open at the end of this run.

## 4. Files

| Path | Contents |
|---|---|
| `results/system-test-results.json` / `.md` | Every system test: steps, expected, actual, verdict |
| `results/acceptance-matrix.json` / `.md` | Every acceptance criterion with its evidence and verdict |
| `results/nfr-results.json` | Raw security, performance and isolation measurements |
| `results/*.before-fix.json` | The same three results from the first run, before DEF-01 to DEF-03 were fixed |
| `results/pytest-junit.xml` | Backend test run (JUnit format) |
| `results/vitest-results.json` | Frontend test run |
| `results/mutation/` | mutmut statistics and the list of surviving mutants |
| `backend/system_tests/` | The scripts that produce the system, NFR and acceptance results |
