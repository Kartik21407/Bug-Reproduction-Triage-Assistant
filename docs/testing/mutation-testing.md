# Mutation Testing Report

**Project:** Bug Reproduction & Triage Assistant (backend)
**Run date:** 30 November 2026
**Result:** **3,552** mutants. **2,954 killed**, **29 timed out**, **565 survived**, **4 not reached by any test**.
**Mutation score: 84.0%**, or **90.7%** when mutants that only change the wording of a message are left out (§4).

---

## 1. What mutation testing measures, and why after 100% coverage

Coverage answers *"did a test run this line?"*. Mutation testing answers *"would a test notice if this line were wrong?"*.

The tool makes thousands of small, deliberate bugs, called **mutants**: `<` becomes `<=`, `and` becomes `or`, a value becomes `None`, an argument is dropped. It then runs the tests against each one:

| Outcome | Meaning |
|---|---|
| **Killed** | At least one test failed. The tests caught the bug. |
| **Timeout** | The mutant made the code hang, e.g. an endless loop. Counted as caught. |
| **Survived** | Every test still passed. Either the tests have a gap, or the mutant changes nothing observable (an *equivalent* mutant). |
| **No tests** | No test runs that code at all |

The backend reached 100% line and branch coverage before this run, yet **16%** of mutants survived. That gap is exactly what this report is about.

## 2. Setup

| Item | Value |
|---|---|
| Tool | **mutmut 3.9.0** |
| Where | Linux container `python:3.12-slim`. mutmut needs a Unix `fork`, which Windows lacks. It ran on a *copy* of `backend/`, so the working tree was never touched. |
| Code mutated | `backend/app/`, 35 modules with mutable functions (`[tool.mutmut]` in `backend/pyproject.toml`) |
| Test suite | The backend pytest suite as it stood before DEF-01 to DEF-03 were fixed: 557 tests, all passing in the container first (baseline: 557 passed, 11 skipped, 41.8 s). For each mutant, mutmut runs only the tests that execute the mutated function. |
| Parallelism | 12 worker processes |
| Duration | 2,195 s (36.6 min), about 1.7 mutants per second |
| Raw results | [`results/mutation/`](results/mutation/): `mutmut-cicd-stats.json`, `all-mutants.txt` (status of every mutant), `surviving-mutants.diff` (the code change of each of the 569 survivors and untested mutants), `survivors-by-category.json` |

**What mutmut 3 does not mutate.** Functions with a decorator are skipped. This was confirmed in the results: `login`, `register`, every other FastAPI route handler, and the Pydantic `@field_validator` / `@model_validator` methods have **0** mutants. Plain helpers such as `get_current_user` (36 mutants) and `_to_read` (13) were mutated.
- The routes' behaviour is checked by the API tests and the 40 [system tests](system-and-acceptance-testing.md) instead.
- The score below is therefore a score of the **non-route logic**: services, rules, verification, masking, search, the report store and template, the GitHub client, and so on.
- The three endpoints added by the DEF fixes are route handlers, so they would not be mutated either.

## 3. Results

```
Total mutants ............ 3,552
  Killed ................. 2,954   83.2%
  Timeout ................    29    0.8%   (counted as detected)
  Survived ...............   565   15.9%
  No tests ...............     4    0.1%

Mutation score = (killed + timeout) / total = 2,983 / 3,552 = 84.0%
```

### 3.1 Score by module

Sorted from strongest to weakest. *Score* = (killed + timeout) / mutants.

| Module (`app.`…) | Mutants | Killed | Timeout | Survived | No tests | Score |
|---|---:|---:|---:|---:|---:|---:|
| `db` | 1 | 1 | 0 | 0 | 0 | 100.0% |
| `api.triage` | 19 | 19 | 0 | 0 | 0 | 100.0% |
| `corpus.embedding` | 11 | 11 | 0 | 0 | 0 | 100.0% |
| `analysis.completeness` | 25 | 25 | 0 | 0 | 0 | 100.0% |
| `analysis.questions` | 87 | 86 | 0 | 1 | 0 | 98.9% |
| `api.analysis` | 65 | 62 | 0 | 3 | 0 | 95.4% |
| `triage.rules` | 190 | 179 | 2 | 5 | 4 | 95.3% |
| `report.markdown` | 86 | 81 | 0 | 5 | 0 | 94.2% |
| `analysis.masking` | 136 | 123 | 5 | 8 | 0 | 94.1% |
| `api.admin` | 65 | 61 | 0 | 4 | 0 | 93.8% |
| `triage.service` | 62 | 57 | 0 | 5 | 0 | 91.9% |
| `report.store` | 377 | 344 | 0 | 33 | 0 | 91.2% |
| `corpus.thresholds` | 73 | 66 | 0 | 7 | 0 | 90.4% |
| `report.template` | 164 | 148 | 0 | 16 | 0 | 90.2% |
| `models.types` | 10 | 9 | 0 | 1 | 0 | 90.0% |
| `api.duplicates` | 91 | 80 | 0 | 11 | 0 | 87.9% |
| `corpus.importer` | 168 | 147 | 0 | 21 | 0 | 87.5% |
| `api.generated_report` | 95 | 74 | 9 | 12 | 0 | 87.4% |
| `api.reports` | 35 | 23 | 7 | 5 | 0 | 85.7% |
| `deps` | 44 | 34 | 3 | 7 | 0 | 84.1% |
| `github.client` | 274 | 226 | 0 | 48 | 0 | 82.5% |
| `analysis.client` | 78 | 64 | 0 | 14 | 0 | 82.1% |
| `api.github` | 112 | 90 | 0 | 22 | 0 | 80.4% |
| `analysis.verification` | 204 | 161 | 0 | 43 | 0 | 78.9% |
| `corpus.sync` | 151 | 118 | 1 | 32 | 0 | 78.8% |
| `security` | 54 | 42 | 0 | 12 | 0 | 77.8% |
| `corpus.github` | 135 | 104 | 0 | 31 | 0 | 77.0% |
| `corpus.explain` | 151 | 116 | 0 | 35 | 0 | 76.8% |
| `corpus.search` | 244 | 184 | 2 | 58 | 0 | 76.2% |
| `admin` | 100 | 76 | 0 | 24 | 0 | 76.0% |
| `corpus.scheduler` | 41 | 27 | 0 | 14 | 0 | 65.9% |
| `api.auth` | 21 | 13 | 0 | 8 | 0 | 61.9% |
| `schemas.report` | 35 | 20 | 0 | 15 | 0 | 57.1% |
| `corpus.cli` | 146 | 82 | 0 | 64 | 0 | 56.2% |
| `api.analytics` | 2 | 1 | 0 | 1 | 0 | 50.0% |
| **Total** | **3,552** | **2,954** | **29** | **565** | **4** | **84.0%** |

The core decision logic is strongest: questions, completeness, triage rules, masking and the Markdown renderer all score above 94%. The weakest modules are the operator command lines (`corpus.cli`, `admin`), whose help texts and option flags are rarely asserted, and the PostgreSQL-only search path (§4.3).

The 4 *no tests* mutants are all in `triage.rules._compile`, which builds the keyword patterns once, when the module is imported. mutmut maps tests to functions while tests run, after that import has already happened.

## 4. What survived, and what it means

Every one of the 569 survivors and untested mutants was sorted by the kind of change it makes, using its diff:

| Category | Count | Share | What the mutant does |
|---|---:|---:|---|
| **A. Message wording** | 221 | 38.8% | Changes only the text inside a string, e.g. `"Not authenticated"` → `"XXNot authenticatedXX"` or `"NOT AUTHENTICATED"`. Mostly error details, log lines, CLI help. |
| **B. Message removed** | 41 | 7.2% | Drops a message argument or sets it to `None`, e.g. `SecretUnreadableError(None)` |
| **C. Logic** | 303 | 53.3% | Changes an operator, a constant, a condition, or an argument the code depends on |
| **D. No tests** | 4 | 0.7% | See §3.1 |

**A and B are low risk.** Tests deliberately check status codes and behaviour rather than exact sentences, so a reworded message breaks no test. Leaving these 262 mutants out gives **2,983 / 3,290 = 90.7%**. Tests that pin every message would be brittle, so the project accepts this.

**C is where the real gaps are.** Reading all 303 logic survivors gives the groups below. Each group has a representative diff and a verdict.

### 4.1 Equivalent mutants: cannot be killed, no action needed

A change that cannot alter any observable result:

| Example (`-` original, `+` mutant) | Why it is equivalent |
|---|---|
| `masking.detect_masked_items`: `candidates += …` → `candidates = …` | It is the first addition to an empty list, so `+=` and `=` give the same list |
| `masking`: `last_end = -1` → `-2` | Start offsets are never negative, so any value below 0 behaves the same |
| `auth._set_session_cookie`: `samesite="lax"` removed | Starlette's default for `samesite` is already `"lax"` |
| `security.create_session_token`: `algorithm=settings.jwt_algorithm` removed | PyJWT's default algorithm is HS256, the configured value |
| `generated_report._move_state`: `<` → `<=` | Moving a report to the state it is already in changes nothing |
| `search._cosine`: `zip(a, b, strict=True)` → `strict=False` | The vectors always have the same 384 dimensions, so `strict` never fires |

### 4.2 Boundary values not tested: real gaps

The tests check a value well inside a limit and one well outside, but not the limit itself. These mutants survive:

| Mutant | Gap |
|---|---|
| `thresholds.validate`: `0 <= value <= 1` → `0 < value <= 1`, and → `value < 1` | No test sets a threshold to exactly 0 or exactly 1 |
| `search.find_duplicates`: `s.score >= limits.possible` → `>` | `label_for` is tested at exactly 0.60, but the *filter* that hides low scores is not |
| `api.github._issue_title`: `len(title) <= 200` → `< 200`; `[: 200 - 3]` → `[: 200 - 4]`; and `… + "..."` → `… - "..."` | **No test uses a title longer than 200 characters, so truncation never runs.** The last mutant would raise a `TypeError` if executed, and it still survives. Line coverage reports 100% because the truncation sits inside a one-line `x if cond else y`, and coverage.py does not count the two halves of that expression as separate branches. |
| `importer._validate`: `len(id) > MAX_ID_LENGTH` → `>=` | No id of exactly the maximum length |
| `schemas.report`: `len(items) > MAX_ITEMS` → `>=` | No list of exactly 50 items |
| `verification.shares_content`: `>= 0.5` → `> 0.5` | No case of exactly half the words shared |

### 4.3 PostgreSQL search: SQL structure invisible to unit tests

`search._score_in_postgresql` runs only on PostgreSQL. The unit suite runs on SQLite, so the function is tested with a fake session that returns fixed rows. Mutants that break the *SQL itself* therefore survive:
- `.order_by(None)`
- `.limit(None)`
- a wrong join condition
- even `BugReport.user_id == report.user_id` → `!=`, which would offer *other users'* reports as candidates

**This is covered at a higher level.** The system tests run on real PostgreSQL. The [NFR isolation check](non-functional-testing.md#4-per-user-data-isolation-nfr-15-us-02) files a report with *identical* text as a second user and confirms that the first user's report is never a candidate. ST-23 confirms ranking and the top-five limit. Both would fail with these mutants.

**Finding:** the CI workflow already starts a PostgreSQL + pgvector service and sets `DATABASE_URL` to it. But `tests/conftest.py` always builds its own in-memory SQLite engine, so **the CI database is never used**. Letting the suite run against `DATABASE_URL` when it points to PostgreSQL would kill this whole group in every CI run.

### 4.4 Values passed along but never asserted

The tests check that a field arrives, but not every attribute riding with it:
- `report.store._to_value` and `_model_row`: `confidence=row.confidence` → `None`; `reason=…` → `None`
- `verification.verify_field`: the same for `confidence` and `reason`
- `api.analysis._read_questions`: `answered_at=row.answered_at` → `None`
- `api.duplicates.read_candidates`: `explanation=explain(…)` → `None`. This is the same blind spot that let **DEF-02** reach the live system. The fix added `test_each_candidate_explains_why_it_looks_similar`, which asserts the explanation's terms and would kill these mutants. Not re-measured: the mutation run predates the fix.

### 4.5 Configuration that is read but whose effect is not checked

- `api.auth._set_session_cookie`: `max_age=… * 60` → `None` (a cookie that lasts until the browser closes) and → `* 61` both survive. The cookie test checks `HttpOnly` and `SameSite` but not `Max-Age`. System test ST-06 does check `Max-Age=3600` on the live server, so NFR-03 is verified, but not at unit level.
- `corpus.scheduler.run_once`, `corpus.sync._run`, `corpus.github.fetch_issues`: the optional GitHub token → `None`. The import still works, so no test notices, but it would fall back to GitHub's 60-requests-an-hour limit.
- `security.create_session_token`: `datetime.now(UTC)` → `datetime.now(None)`. In the UTC container both are the same instant. On a server whose clock is not set to UTC, a naive local time would shift the token's `iat` and `exp` by the server's offset. No test runs under a non-UTC timezone.

### 4.6 Other notable gaps

- `api.analytics._week_start`: `day - timedelta(days=day.weekday())` → `+`. Weeks would start on the wrong day. The tests count reports per week but never assert which date a week starts on.
- `corpus.explain._normalise`: 11 mutants of the plural-folding rules (`crashes`→`crash`, `settings`→`setting`) survive. Only a few words are tested.
- `search._cosine`: `** 0.5` → `** 1.5`. The test vectors all have length 1, where both give the same answer. A test with non-unit vectors would kill it.
- `corpus.cli` and `admin`: argparse details (`required=True`, defaults, `type=int`) survive because the tests call the commands with complete, valid arguments.

## 5. Recommended tests

Ordered by value. Each line names the survivors it would kill.

| # | Test to add | Kills |
|---|---|---|
| 1 | Run the API suite against PostgreSQL in CI (`conftest.py` honours `DATABASE_URL`) | §4.3, ~40 mutants |
| 2 | Session cookie carries `Max-Age=3600` | §4.5 cookie mutants |
| 3 | Thresholds of exactly 0 and 1 are accepted; a candidate scoring exactly the possible threshold is shown | §4.2 thresholds, search filter |
| 4 | Issue title of exactly 200 characters is unchanged; 201 becomes 197 + "..." | 5 mutants in `_issue_title`, and the first test ever to run its truncation |
| 5 | Confidence and reason survive store → read and verification | §4.4 |
| 6 | `by_week[*].week_start` is always a Monday | `_week_start` |
| 7 | The configured sync token reaches GitHub (fake `_get_page` records it) | §4.5 token mutants |
| 8 | Boundary lengths: id of exactly the maximum, list of exactly 50 items | §4.2 |
| 9 | Session token `exp − now ≈ 3600 s` under a non-UTC `TZ` | `datetime.now(None)` |

## 6. How to reproduce

From the repository root (Docker required; works the same on Windows, macOS and Linux):

```bash
docker run --rm -v "$PWD:/src:ro" -v "$PWD/mutation-out:/out" python:3.12-slim bash -c '
  cp -r /src/backend /work && cp /src/requirements.txt / && cd /work &&
  pip install -q -r /requirements.txt mutmut==3.9.0 &&
  mutmut run --max-children 12;
  mutmut export-cicd-stats && cp mutants/mutmut-cicd-stats.json /out/ &&
  mutmut results --all true > /out/all-mutants.txt'
```

`mutmut show <name>` prints the diff of one mutant, and `mutmut browse` opens an interactive viewer. On Linux or macOS, `cd backend && mutmut run` also works directly, and writes its working copy to `backend/mutants/` (ignored by git).
