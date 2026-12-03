# GUI Testing Report

**Project:** Bug Reproduction & Triage Assistant (React frontend)
**Run date:** 1 December 2026
**Result:** **250 of 250** component-level GUI tests passed in 30 suites, and **26 of 26** end-to-end browser tests passed (13 scenarios in Chromium and Firefox, §7). Coverage of the frontend code is **100%** on statements (4,045), branches (1,041), functions (310) and lines (4,045).

---

## 1. Tools

| Tool | Version | Role |
|---|---|---|
| Vitest | 2.1.9 | Test runner and assertions |
| React Testing Library | 16.3.3 | Renders real components and finds elements the way a user does |
| @testing-library/user-event | 14.6.7 | Simulates real typing, clicking, selecting and tabbing, with the browser's event order |
| @testing-library/jest-dom | 6.9.1 | Screen assertions such as `toBeInTheDocument`, `toBeDisabled`, `toHaveValue` |
| jsdom | 25.0.1 | Browser DOM in Node |
| @vitest/coverage-v8 | 2.1.9 | Statement, branch, function and line coverage |
| Playwright (`@playwright/test`) | 1.65.1 | End-to-end tests in real Chromium and Firefox against the real server (§7) |

Run with `cd frontend && npm test` (all suites), or `npm run test:coverage` for the coverage report. The coverage run fails below 100% on any of the four measures. The browser tests run with `npm run test:e2e` (§7). CI runs all three on every push and pull request.

## 2. Approach

**Tests use the screen the way a user does.** Elements are found by their accessible role and name (`getByRole('button', { name: 'Save' })`), by their visible label (`getByLabelText('Bug description')`) or by text. Test ids and CSS classes are not used. A test therefore breaks when something a user relies on changes, and not when markup is reorganised. As a side effect, every control the tests touch is proven to have an accessible name.

**Real pages, fake network.** Each page is rendered with its real router (`MemoryRouter`) and data layer (TanStack Query), exactly as in the app. Only `fetch`, the single boundary between the browser and the server, is replaced. A fake answers each request and records it. This lets a test check two things:

1. what the user **sees**, for every server answer: success, 404, 409, 422, 500, network failure, and a request still pending;
2. what the page **sends**: method, path and body. For example, *"nothing is sent to GitHub until Confirm is clicked"* is checked by asserting that no POST was recorded.

**Real interaction.** `user-event` types character by character, clicks, selects options and confirms dialogs (`window.confirm` stubbed to answer yes or no). Debounced search, disabled buttons while saving, and "Copied" feedback are all checked as a user would experience them.

**Every component on its own too.** Shared components (section editor, environment panel, masked-item list, duplicate list, and others) are also rendered directly with plain props, so each of their branches is reached without going through a page.

**White-box completion.** The `*.edges.test.tsx` suites were added to reach every remaining branch: load failures, pending states, server messages versus fallback wording, and routes without an id. Two defensive guards that no user action can reach are excluded with a `/* v8 ignore next */` comment that states why:
- `GeneratedReport.tsx`: copying before the Markdown has loaded, but the button is disabled until then.
- `ReportDetail.tsx`: deleting with no report id, but no Delete button is shown without a report.

## 3. Suites

| Suite (`frontend/src/tests/`) | What it covers | Tests | Passed | Time (s) |
|---|---|---:|---:|---:|
| `ReportDetail.test.tsx` | Smoke test that the suite runs | 1 | 1 | 0.00 |
| `app/Core.test.tsx` | Entry point, App shell, query retry rule, API client errors, current-user query, admin route | 13 | 13 | 1.77 |
| `components/Attachments.test.tsx` | Attachment picker validation, multipart upload, previews, PDF links, removal, error handling | 18 | 18 | 12.59 |
| `components/Components.test.tsx` | Every shared component on its own: section editor, environment panel, duplicate list, questions, masked items, password field, field card, source panel, report input | 30 | 30 | 8.11 |
| `pages/Admin.edges.test.tsx` | Admin load failures, reactivation, reset to defaults, every import status | 8 | 8 | 9.10 |
| `pages/Admin.test.tsx` | Deactivate accounts, thresholds, import settings (US-03, US-28, US-31) | 7 | 7 | 7.74 |
| `pages/AnalysisReview.edges.test.tsx` | Analysis load failures, error messages, missing fields, environment add/remove | 5 | 5 | 4.56 |
| `pages/AnalysisReview.test.tsx` | Extracted fields, labels, source highlight, steps warning, questions, environment (US-08 to US-14, US-33) | 8 | 8 | 5.71 |
| `pages/Analytics.test.tsx` | Three charts and the empty state (US-29) | 3 | 3 | 0.79 |
| `pages/AppShell.test.tsx` | Navigation, Admin link by role, route guards, sign out (US-01, US-03) | 7 | 7 | 3.13 |
| `pages/Dashboard.test.tsx` | Report counts, recent reports, first-report prompt, missing fields (US-30) | 4 | 4 | 2.21 |
| `pages/GeneratedReport.edges.test.tsx` | Report load failures, every line type, triage edit/reset, failed save and reset, cancel | 11 | 11 | 6.50 |
| `pages/GeneratedReport.test.tsx` | Template, Not provided, links, edit, reset, copy Markdown, warnings, review (US-23 to US-25) | 16 | 16 | 11.20 |
| `pages/GitHubIssue.edges.test.tsx` | Preview failures, warnings, own-report links, network failure on filing | 5 | 5 | 1.01 |
| `pages/GitHubIssue.test.tsx` | Preview, Confirm only, duplicate acknowledgement, double click, failure (US-27) | 7 | 7 | 4.44 |
| `pages/GitHubNavigation.test.tsx` | Way to GitHub settings from filing a report and back again, unsaved-token guard, safe return paths | 19 | 19 | 6.20 |
| `pages/GitHubSettings.edges.test.tsx` | Load failure, blank token, Checking… state, disconnect, repository errors | 6 | 6 | 2.04 |
| `pages/GitHubSettings.test.tsx` | Token entry, hidden token, invalid token, repository list and choice (US-26) | 5 | 5 | 5.92 |
| `pages/History.test.tsx` | List, empty state, debounced search, filters (US-06) | 5 | 5 | 2.33 |
| `pages/Login.test.tsx` | Inline validation, generic error, redirect (US-01) | 3 | 3 | 2.53 |
| `pages/MaskingReview.edges.test.tsx` | Load failures, kept-corrections notice, Analysing… state, undoing choices | 9 | 9 | 5.59 |
| `pages/MaskingReview.test.tsx` | Detected items, nothing detected, restore, manual mask (US-32) | 4 | 4 | 3.85 |
| `pages/NewReport.test.tsx` | Length rules, empty input, submit, Clear with confirmation, counter (US-04, US-05) | 6 | 6 | 4.31 |
| `pages/OtherPages.edges.test.tsx` | Dashboard, Analytics, History, Login, Register and New report failure paths | 12 | 12 | 6.68 |
| `pages/Register.test.tsx` | Password rule, duplicate account, redirect (US-01) | 3 | 3 | 4.45 |
| `pages/ReportDetail.edges.test.tsx` | Load failure, analysed-report links, logs, Saving… state, server message, cancel | 6 | 6 | 5.53 |
| `pages/ReportDetail.test.tsx` | View, 404, edit, save, delete with confirmation (US-07) | 6 | 6 | 5.92 |
| `pages/TriageReview.edges.test.tsx` | Load failures per section, failed override, Searching… state, failed decision | 6 | 6 | 4.36 |
| `pages/TriageReview.test.tsx` | Suggestions, overrides, search, labels, decisions, change log, explanations (US-15 to US-22) | 14 | 14 | 6.62 |
| `pages/Welcome.test.tsx` | Landing page for visitors and signed-in users | 3 | 3 | 1.43 |
| **Total** | | **250** | **250** | **146.60** |

Times are the sum of the tests' own durations. With setup and the jsdom environment, a full run takes about 25 s on 12 CPUs.

## 4. Representative GUI test cases

A selection from the 250 tests, written as test cases. The full list, with every result, is in the [appendix](#appendix-every-gui-test-and-its-result).

| Test ID | Screen | Story | User action | Expected on screen | Result |
|---|---|---|---|---|---|
| GT-01 | Register | US-01 c1 | Enter a 7-character password, submit | Inline error; nothing sent to the server | Pass |
| GT-02 | Register | US-01 c2 | Submit an email the server says exists (409) | "Account already exists" | Pass |
| GT-03 | Login | US-01 c3 | Submit wrong credentials | One generic error, no hint which field | Pass |
| GT-04 | App shell | US-01 c5 | Click Sign out | Returned to the landing page | Pass |
| GT-05 | App shell | US-03 c3 | Ordinary user opens the app; then visits /admin | No Admin link; redirected away from /admin | Pass |
| GT-06 | New report | US-04 c2 | Submit text under 20 characters | Inline error; no request sent | Pass |
| GT-07 | New report | US-04 c4 | Type, press Clear, answer the confirmation | Box emptied only after "OK"; kept on "Cancel" | Pass |
| GT-08 | History | US-06 c3 | Type a search term | One request with the term, after the debounce delay | Pass |
| GT-09 | History | US-06 c4 | Open with no reports | Empty state explaining how to create the first report | Pass |
| GT-10 | Report detail | US-07 c2 | Click Delete, confirm | Report deleted, history shown; nothing deleted on Cancel | Pass |
| GT-11 | Masking review | US-32 c2, c3 | Mark an item "Not a secret", mask a value by hand, run analysis | The request carries exactly the restored and manual values | Pass |
| GT-12 | Analysis | US-12 c1 | Click "View source text" | The quote is highlighted in the original text; "Clear highlight" removes it | Pass |
| GT-13 | Analysis | US-09 c5 | Open an analysis with more than seven steps | Review warning shown | Pass |
| GT-14 | Analysis | US-14 c5 | Answer a follow-up question | Answer sent; question shown as answered | Pass |
| GT-15 | Triage | US-15 c3, c4 | Change severity in its dropdown | Override sent; marked as changed by a person | Pass |
| GT-16 | Triage | US-20 c1, c3 | Click "Find similar issues" | Candidates most similar first, labelled Likely/Possible; never "is a duplicate" | Pass |
| GT-17 | Triage | US-21 c1 | Click "Duplicate", then click it again | Decision recorded, then taken back | Pass |
| GT-18 | Generated report | US-23 c1, c2 | Open the report | 13 headings in order; "Not provided" for each gap | Pass |
| GT-19 | Generated report | US-24 c2, c3 | Edit Summary and save; then "Reset to suggested" | New text shown; suggestion restored | Pass |
| GT-20 | Generated report | — | Save fails on the server | "Could not save that change"; editor stays open with the text typed | Pass |
| GT-21 | Generated report | US-25 c1 | Click "Copy as Markdown" (allowed / blocked by the browser) | Copied, button shows "Copied"; when blocked, text shown to copy by hand | Pass |
| GT-22 | GitHub settings | US-26 c3 | Type a token | Field is a password field; cleared after connecting | Pass |
| GT-23 | GitHub issue | US-27 c2 | Open the preview | No POST recorded until Confirm is clicked | Pass |
| GT-24 | GitHub issue | US-27 c3 | A Likely duplicate exists | Confirm disabled until the acknowledgement box is ticked | Pass |
| GT-25 | GitHub issue | US-27 c4 | Click Confirm while filing is pending | Button disabled ("Filing…"); only one request sent | Pass |
| GT-26 | GitHub issue | US-27 c6 | GitHub refuses the issue | Error shown; preview (the draft) kept | Pass |
| GT-27 | Analytics | US-29 c2 | Open with no reports | Empty state instead of charts | Pass |
| GT-28 | Admin | US-31 c1 | Enter an empty or invalid threshold | Refused before sending, or the server's reason shown | Pass |
| GT-29 | Report pages (detail, masking, analysis, triage, report, GitHub) | NFR-15 | Server answers 404 | "Report not found" with nothing about whether the id exists | Pass |
| GT-30 | Forms and report pages | NFR-12 | Server unreachable (network error) | Readable fallback message; nothing crashes | Pass |

## 5. Coverage by area

| Area | Files | Statements | Branches | Functions | Lines |
|---|---:|---:|---:|---:|---:|
| App entry and routes (`main.tsx`, `App.tsx`, `router.tsx`) | 3 | 45/45 | 2/2 | 2/2 | 45/45 |
| Pages | 15 | 2,052/2,052 | 532/532 | 87/87 | 2,052/2,052 |
| Components | 18 | 1,125/1,125 | 247/247 | 58/58 | 1,125/1,125 |
| Layout (shell, guards, navigation) | 5 | 182/182 | 39/39 | 10/10 | 182/182 |
| Hooks (server data) | 10 | 483/483 | 157/157 | 136/136 | 483/483 |
| `lib` (API client, query client, input rules, attachments, return paths) | 5 | 141/141 | 64/64 | 17/17 | 141/141 |
| `types` (shared constants) | 1 | 17/17 | — | — | 17/17 |
| **Total** | **57** | **4,045/4,045 (100%)** | **1,041/1,041 (100%)** | **310/310 (100%)** | **4,045/4,045 (100%)** |

## 6. Limits of the component tests, and how §7 covers them

- **jsdom is not a browser.** It has no layout, CSS or pixel rendering. Recharts charts render their structure and numbers, not their drawing. The end-to-end tests in §7 run in real browsers, so every element they use is really rendered, visible and clickable. Pixel-level checks (colour contrast, responsive breakpoints) are still not automated.
- **One engine.** The component tests use jsdom only. The end-to-end tests run every scenario in **Chromium and Firefox**. Safari (WebKit) is not part of the suite; adding it is one more entry under `projects` in `playwright.config.ts`.
- **The server is faked.** These tests prove the pages handle each answer correctly, not that the server sends it. The end-to-end tests in §7 close that gap for the main workflow by using the real server. The real server is also covered by the [system tests](system-and-acceptance-testing.md). Those found three things the pages relied on that the server did not provide (DEF-01 to DEF-03: the triage change log, the duplicate explanation, and the missing-fields list), while the GUI tests for those pages passed. All three were fixed on the server, and no page needed changing.

## 7. End-to-end GUI tests in real browsers (Playwright)

**What runs.** `npm run test:e2e` (in `frontend/`) starts two servers and then drives the app in real Chromium and Firefox:

1. the **real FastAPI backend**, from `backend/system_tests/e2e_server.py`, on a fresh throwaway SQLite database file;
2. the **real React app**, on the Vite dev server, which proxies `/api` to that backend exactly as in local development.

Nothing in the application is faked. The backend runs with no Gemini key, so analysis takes its documented fallback (NFR-12): every extracted field is Missing and nothing is invented. Masking, triage rules, the report template, editing, history, access control and sessions all run for real. Duplicate search (which downloads a 90 MB embedding model) and GitHub filing (which needs a real GitHub account) are not part of this suite. They are covered by the system tests (ST-22 to ST-25, ST-29, ST-30) and the component tests.

**Isolation.** Every test signs up its own user with a unique email, so no test depends on another, and they can run in any order. Tests run one at a time because SQLite allows one writer.

**Where.** `frontend/e2e/*.spec.ts`, configured in `frontend/playwright.config.ts`. CI runs them in the `e2e` job on every push and pull request and keeps the HTML report as a build artifact. Raw results: [`results/playwright-results.json`](results/playwright-results.json).

**Result: 26 of 26 passed** (13 scenarios × 2 browsers), 0 flaky, in 1 min 52 s.

| ID | Scenario | Requirement | Chromium | Firefox |
|---|---|---|---|---|
| E2E-01 | Register, see "Account created", sign in, see the dashboard greeting, sign out; a protected page then redirects to sign-in | US-01 c1, c5; NFR-03 | Pass (4.4 s) | Pass (8.1 s) |
| E2E-02 | A 7-character password is refused inline, and no request reaches the server | US-01 c1 | Pass (0.8 s) | Pass (2.9 s) |
| E2E-03 | A wrong password and an unknown email give the same generic message | US-01 c3 | Pass (1.2 s) | Pass (3.2 s) |
| E2E-04 | A signed-out visitor is sent to the landing page from `/` and to sign-in from app pages | US-01 | Pass (1.2 s) | Pass (4.3 s) |
| E2E-05 | An ordinary user sees no Admin link, and `/admin` sends them back to the dashboard | US-03 c3 | Pass (1.2 s) | Pass (3.6 s) |
| E2E-06 | A report with logs is submitted, shown unchanged as a Draft, and listed in history | US-04 c3; US-05; US-06 | Pass (2.1 s) | Pass (3.9 s) |
| E2E-07 | The masked preview hides the email and password; a value masked by hand is sent with the analysis request; the analysis page opens | US-32 c1 to c3; NFR-05 | Pass (2.6 s) | Pass (5.0 s) |
| E2E-08 | Triage suggests High severity ("Mentions crashes") and Sometimes; changing severity to Low marks it "Changed by you" and survives a reload | US-15 to US-17; NFR-08 | Pass (3.0 s) | Pass (7.8 s) |
| E2E-09 | The generated report has 13 sections and a warning; editing Summary survives a reload; Reset restores it; Mark as reviewed changes the status | US-23, US-24, US-25 | Pass (3.6 s) | Pass (9.6 s) |
| E2E-10 | Text under 20 characters is refused inline with no request; Clear keeps the text on Cancel and empties it on OK | US-04 c2, c4 | Pass (1.1 s) | Pass (3.9 s) |
| E2E-11 | History search is case-insensitive, shows nothing for no match, and shows everything again when cleared | US-06 c3 | Pass (2.2 s) | Pass (4.0 s) |
| E2E-12 | A report is edited and saved; Delete does nothing on Cancel and deletes on OK (the API then answers 404) | US-07 | Pass (2.2 s) | Pass (3.8 s) |
| E2E-13 | A second user opening the first user's report sees "Report not found." and none of its text; the API answers 404 | US-02; NFR-15 | Pass (3.5 s) | Pass (7.9 s) |

**How to reproduce.**

```bash
cd frontend
npm ci
npx playwright install chromium firefox
npm run test:e2e            # both browsers; HTML report in frontend/playwright-report/
npx playwright test --ui    # optional: watch each step in the browser
```

`python` on the PATH must have the backend's dependencies (`pip install -r requirements.txt`); set `PYTHON` to use another interpreter.

---

## Appendix: every GUI test and its result

### `ReportDetail.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| ReportDetail frontend tests runs the frontend test suite | Pass | 2 |

### `app/Core.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| main.tsx mounts the app into #root in strict mode | Pass | 824 |
| App sends a visitor with no session to the welcome page | Pass | 808 |
| queryClient never retries an ended session | Pass | 1 |
| queryClient retries any other failure once | Pass | 1 |
| queryClient never retries a mutation | Pass | 1 |
| api uses the first validation message from a 422 | Pass | 2 |
| api falls back to the status text for an empty validation list | Pass | 4 |
| api falls back to the status text for a body without detail | Pass | 2 |
| api falls back to the status text for a body that is not JSON | Pass | 1 |
| api returns nothing for a 204 | Pass | 3 |
| api sends no body for a PATCH or PUT without one, and JSON when given one | Pass | 3 |
| useCurrentUser treats a failure other than 401 as a real error | Pass | 74 |
| AdminRoute shows the admin page to an administrator | Pass | 49 |

### `components/Attachments.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Choosing files on the New report page creates the report, then sends each chosen file to it | Pass | 5436 |
| Choosing files on the New report page keeps the report when a file fails, and says which file and why | Pass | 1558 |
| Choosing files on the New report page sends no file when the report itself is refused | Pass | 1626 |
| Choosing files on the New report page turns away the wrong type, an empty file and one over 4 MB, before anything is sent | Pass | 209 |
| Choosing files on the New report page holds at most five files, then stops offering more | Pass | 226 |
| Choosing files on the New report page removes a chosen file, and Clear removes them all | Pass | 420 |
| Choosing files on the New report page locks the picker while the report is being sent | Pass | 1928 |
| The attachments on a report shows an image as a preview and a PDF as a link, each opening in a new tab | Pass | 151 |
| The attachments on a report says so while loading, when there are none, and when they cannot be loaded | Pass | 65 |
| The attachments on a report says the list could not be loaded | Pass | 67 |
| The attachments on a report uploads a file added here and lists it, reporting any that fail | Pass | 312 |
| The attachments on a report offers no more uploads once a report has five files | Pass | 59 |
| The attachments on a report removes a file only after confirmation | Pass | 197 |
| The attachments on a report says so when a file cannot be removed | Pass | 131 |
| Upload plumbing sends a file as multipart form data and lets the browser set the content type | Pass | 3 |
| Upload plumbing writes sizes the way people read them | Pass | 1 |
| Upload plumbing still answers an ordinary JSON request with a JSON content type | Pass | 2 |
| Attachments on the report page appear under the report itself | Pass | 196 |

### `components/Components.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| ReportSectionEditor saves a triage value chosen from its options | Pass | 1762 |
| ReportSectionEditor shows an empty dropdown while triage has not loaded | Pass | 80 |
| ReportSectionEditor saves frequency and the note together under Additional Information | Pass | 1623 |
| ReportSectionEditor starts from the stored frequency and note | Pass | 48 |
| ReportSectionEditor starts a list from its items and saves each line trimmed | Pass | 617 |
| ReportSectionEditor starts the environment from its details and saves name: value lines | Pass | 752 |
| ReportSectionEditor rejects the environment line "Chrome" and saves nothing | Pass | 408 |
| ReportSectionEditor rejects the environment line ": Chrome" and saves nothing | Pass | 434 |
| ReportSectionEditor rejects the environment line "browser:" and saves nothing | Pass | 368 |
| ReportSectionEditor saves a single text field, starting from its value | Pass | 253 |
| ReportSectionEditor gives a longer box to other text fields | Pass | 14 |
| ReportSectionEditor shows Saving… and blocks a second save while one is in progress | Pass | 22 |
| ReportSectionEditor cancels without saving | Pass | 76 |
| EnvironmentReviewPanel corrects a detail in place | Pass | 422 |
| EnvironmentReviewPanel removes a detail | Pass | 81 |
| EnvironmentReviewPanel sends anything else about the setup, trimmed, and clears the box | Pass | 501 |
| EnvironmentReviewPanel ignores a blank answer even if the form is submitted | Pass | 19 |
| DuplicateCandidateList says there is nothing to compare against yet | Pass | 18 |
| DuplicateCandidateList shows no explanation when the server sent none | Pass | 26 |
| DuplicateCandidateList lists only matching fields when no key terms are shared | Pass | 69 |
| FollowUpQuestionList names a field it has no label for by its own name, and ignores a blank answer | Pass | 18 |
| MaskedItemList masks a restored item again | Pass | 113 |
| MaskedItemList removes a value the person marked by hand | Pass | 100 |
| MaskedItemList ignores a blank manual value even if the form is submitted | Pass | 17 |
| MissingFieldsList says nothing is missing when every count is zero | Pass | 6 |
| PasswordInput shows and hides the password | Pass | 133 |
| ExtractedFieldCard explains an Inferred value and tolerates no source handler | Pass | 78 |
| ExtractedFieldCard offers no source link without a quote, and no reason for an Inferred value without one | Pass | 9 |
| SourceTextPanel shows the text unhighlighted when the quote is not in it | Pass | 12 |
| ReportInput shows the logs error and counts from zero when values are not set yet | Pass | 35 |

### `pages/Admin.edges.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Admin, edge paths shows the server’s reason when accounts cannot be loaded | Pass | 1302 |
| Admin, edge paths falls back to its own words when a section fails before reaching the server | Pass | 2097 |
| Admin, edge paths reactivates a deactivated account, and says when that fails | Pass | 782 |
| Admin, edge paths resets customised thresholds to the defaults | Pass | 901 |
| Admin, edge paths says the automatic import is off when no repository is set | Pass | 433 |
| Admin, edge paths shows an import with no recorded run, with the schedule off | Pass | 282 |
| Admin, edge paths shows an import that is running, and the message of its last run | Pass | 186 |
| Admin, edge paths keeps polling while the stored state says an import is running | Pass | 3119 |

### `pages/Admin.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Admin deactivates another account | Pass | 2029 |
| Admin offers no way to deactivate your own account | Pass | 635 |
| Admin saves two thresholds between 0 and 1 | Pass | 1936 |
| Admin shows the server's reason when thresholds are invalid | Pass | 1067 |
| Admin refuses an empty threshold before sending anything | Pass | 695 |
| Admin shows the import progress and starts an import on request | Pass | 515 |
| Admin saves the repository to import from | Pass | 860 |

### `pages/AnalysisReview.edges.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| AnalysisReview, edge paths says the analysis could not be loaded when it fails | Pass | 444 |
| AnalysisReview, edge paths cannot load an analysis without a report id in the address | Pass | 30 |
| AnalysisReview, edge paths shows error messages and what is still missing | Pass | 369 |
| AnalysisReview, edge paths highlights an error message in the original text, then clears it | Pass | 2099 |
| AnalysisReview, edge paths removes a detail and adds anything else about the setup | Pass | 1617 |

### `pages/AnalysisReview.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| AnalysisReview points to masking review when the report has never been analysed | Pass | 1339 |
| AnalysisReview shows extracted fields with their labels | Pass | 415 |
| AnalysisReview shows a review warning when more than seven steps were extracted | Pass | 625 |
| AnalysisReview highlights the source text when View source is clicked | Pass | 890 |
| AnalysisReview answers a follow-up question | Pass | 1128 |
| AnalysisReview shows an already-answered question as answered, not as a form | Pass | 76 |
| AnalysisReview corrects an environment detail | Pass | 1195 |
| AnalysisReview shows a not-found message for a 404 | Pass | 45 |

### `pages/Analytics.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Analytics shows the three charts with their numbers | Pass | 543 |
| Analytics shows an empty state instead of charts when there are no reports | Pass | 129 |
| Analytics asks for the signed-in user's own numbers only | Pass | 115 |

### `pages/AppShell.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Signed-in shell shows the navigation and the signed-in user | Pass | 883 |
| Signed-in shell hides the Admin link from an ordinary user | Pass | 333 |
| Signed-in shell shows the Admin link to an administrator | Pass | 376 |
| Signed-in shell sends an ordinary user away from the admin page | Pass | 592 |
| Signed-in shell sends a visitor from / to the landing page | Pass | 153 |
| Signed-in shell sends a visitor from a private page to sign in | Pass | 191 |
| Signed-in shell signs out and returns to the landing page | Pass | 599 |

### `pages/Dashboard.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Dashboard counts the reports by where they stand | Pass | 974 |
| Dashboard lists the most recent reports as links with their status | Pass | 549 |
| Dashboard greets a new user with a way to submit their first report | Pass | 310 |
| Dashboard shows the fields most often missing, ranked, with counts | Pass | 371 |

### `pages/GeneratedReport.edges.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| GeneratedReport, edge paths says the report was not found for a 404 | Pass | 614 |
| GeneratedReport, edge paths says the report could not be loaded for any other failure | Pass | 73 |
| GeneratedReport, edge paths cannot load a report without an id in the address | Pass | 56 |
| GeneratedReport, edge paths says the report could not be built when the template fails | Pass | 132 |
| GeneratedReport, edge paths lays out logs, links, numbered steps and notes | Pass | 904 |
| GeneratedReport, edge paths saves a triage value chosen from the report and closes the editor | Pass | 1752 |
| GeneratedReport, edge paths resets a changed triage value to its suggestion | Pass | 384 |
| GeneratedReport, edge paths resets a triage section through the report when triage has not loaded | Pass | 436 |
| GeneratedReport, edge paths says a change could not be saved | Pass | 1281 |
| GeneratedReport, edge paths says a reset could not be saved and keeps the person’s version | Pass | 386 |
| GeneratedReport, edge paths closes the editor on Cancel without saving | Pass | 483 |

### `pages/GeneratedReport.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| GeneratedReport shows every section of the template in order | Pass | 1932 |
| GeneratedReport shows "Not provided" for every missing value | Pass | 528 |
| GeneratedReport shows duplicate candidates as links | Pass | 458 |
| GeneratedReport marks a value that is not confirmed with its label | Pass | 297 |
| GeneratedReport asks for analysis first for a Draft report | Pass | 119 |
| GeneratedReport offers an edit button on every section a person can change | Pass | 1712 |
| GeneratedReport saves an edited section and shows the new value | Pass | 2357 |
| GeneratedReport sends each step as its own item | Pass | 998 |
| GeneratedReport asks for name: value lines in the environment editor | Pass | 749 |
| GeneratedReport resets an edited section to the suggestion | Pass | 336 |
| GeneratedReport only offers a reset on a section that was edited | Pass | 277 |
| GeneratedReport copies the Markdown with one click and records the export | Pass | 580 |
| GeneratedReport shows the text to copy by hand when the browser blocks copying | Pass | 336 |
| GeneratedReport warns about what is still missing before sharing | Pass | 76 |
| GeneratedReport marks an analysed report as reviewed | Pass | 314 |
| GeneratedReport links on to filing the report on GitHub | Pass | 135 |

### `pages/GitHubIssue.edges.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| GitHubIssue, edge paths says the report was not found for a 404 | Pass | 287 |
| GitHubIssue, edge paths says the issue could not be prepared for any other failure | Pass | 37 |
| GitHubIssue, edge paths cannot prepare an issue without a report id in the address | Pass | 20 |
| GitHubIssue, edge paths lists what is incomplete, says None for no labels, and links an own report in-app | Pass | 365 |
| GitHubIssue, edge paths says filing failed when the request never reaches the server | Pass | 303 |

### `pages/GitHubIssue.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| GitHubIssue shows the exact title, body and labels that will be sent | Pass | 467 |
| GitHubIssue sends nothing until Confirm is clicked | Pass | 1255 |
| GitHubIssue needs a Likely duplicate acknowledged before Confirm | Pass | 1027 |
| GitHubIssue cannot be confirmed twice while filing | Pass | 781 |
| GitHubIssue keeps the draft and shows the error when filing fails | Pass | 482 |
| GitHubIssue shows the stored link for a report that was already filed | Pass | 140 |
| GitHubIssue points to GitHub settings when no repository is chosen | Pass | 285 |

### `pages/GitHubNavigation.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| The way to GitHub settings from filing a report links the repository to GitHub and offers to change it, coming back here | Pass | 1359 |
| The way to GitHub settings from filing a report asks for a repository when none is chosen | Pass | 469 |
| The way to GitHub settings from filing a report offers no change once the report has been filed | Pass | 309 |
| The way to GitHub settings from filing a report points to settings, and back, when GitHub refuses the filing | Pass | 756 |
| Coming back from GitHub settings offers the way back to the report it was opened from | Pass | 294 |
| Coming back from GitHub settings shows only Home when opened from the menu | Pass | 221 |
| Coming back from GitHub settings never sends anyone off the app, whatever the address says | Pass | 188 |
| Coming back from GitHub settings says it saved and offers to continue filing after a repository is chosen | Pass | 1078 |
| Coming back from GitHub settings will not save a repository while a new token is typed but not connected | Pass | 1507 |
| safeReturnPath accepts /reports/r1/github as /reports/r1/github | Pass | 1 |
| safeReturnPath accepts /reports/0f3a-77 as /reports/0f3a-77 | Pass | 6 |
| safeReturnPath accepts null as null | Pass | 1 |
| safeReturnPath accepts  as null | Pass | 8 |
| safeReturnPath accepts https://evil.example as null | Pass | 1 |
| safeReturnPath accepts //evil.example as null | Pass | 0 |
| safeReturnPath accepts /reports/r1/github?x=1 as null | Pass | 0 |
| safeReturnPath accepts /admin as null | Pass | 0 |
| safeReturnPath accepts javascript:alert(1) as null | Pass | 0 |
| safeReturnPath builds the settings address that comes back to a path | Pass | 0 |

### `pages/GitHubSettings.edges.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| GitHubSettings, edge paths says the settings could not be loaded | Pass | 349 |
| GitHubSettings, edge paths ignores a blank token even if the form is submitted | Pass | 155 |
| GitHubSettings, edge paths shows Checking… while GitHub checks the token | Pass | 868 |
| GitHubSettings, edge paths disconnects | Pass | 239 |
| GitHubSettings, edge paths shows why repositories could not be listed | Pass | 75 |
| GitHubSettings, edge paths falls back to its own words when choosing a repository fails before reaching GitHub | Pass | 351 |

### `pages/GitHubSettings.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| GitHubSettings accepts a token, then shows the account and clears the field | Pass | 4110 |
| GitHubSettings keeps the token hidden while it is typed | Pass | 105 |
| GitHubSettings shows a clear error for a token GitHub does not accept | Pass | 643 |
| GitHubSettings lists only the repositories the server returns and saves the choice | Pass | 930 |
| GitHubSettings says so when the token cannot file issues anywhere | Pass | 130 |

### `pages/History.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| History shows the empty state explaining how to create the first report | Pass | 723 |
| History lists reports with severity and status shown, even while unset | Pass | 179 |
| History sends the search term to the API after the debounce delay | Pass | 681 |
| History sends the selected severity and status as filters | Pass | 468 |
| History shows a different empty message when filters produce no matches | Pass | 280 |

### `pages/Login.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Login shows inline errors for an invalid email and an empty password | Pass | 1009 |
| Login shows the generic error message on a failed login | Pass | 635 |
| Login navigates to / after a successful login | Pass | 887 |

### `pages/MaskingReview.edges.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| MaskingReview, edge paths says the report was not found for a 404 | Pass | 562 |
| MaskingReview, edge paths says the report could not be checked for any other failure | Pass | 110 |
| MaskingReview, edge paths cannot check a report without an id in the address | Pass | 52 |
| MaskingReview, edge paths lists the corrections ["summary"] that re-analysis keeps | Pass | 344 |
| MaskingReview, edge paths lists the corrections ["steps","workaround"] that re-analysis keeps | Pass | 203 |
| MaskingReview, edge paths lists the corrections ["title","environment","frequency"] that re-analysis keeps | Pass | 318 |
| MaskingReview, edge paths says something went wrong when analysis never reaches the server | Pass | 1366 |
| MaskingReview, edge paths shows Analysing… while analysis runs, then the server’s reason when it fails | Pass | 683 |
| MaskingReview, edge paths sends only what is still chosen after a restore and a manual mask are taken back | Pass | 1955 |

### `pages/MaskingReview.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| MaskingReview shows the detected items by type | Pass | 558 |
| MaskingReview shows a review is still available when nothing was detected | Pass | 165 |
| MaskingReview marks a detected item as not a secret | Pass | 1389 |
| MaskingReview adds and runs analysis with a manually masked value | Pass | 1742 |

### `pages/NewReport.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| NewReport shows an inline error and does not submit when the text is too short | Pass | 1212 |
| NewReport does not submit empty input | Pass | 151 |
| NewReport submits valid text and shows a confirmation | Pass | 1233 |
| NewReport Clear button empties the box after the user confirms | Pass | 780 |
| NewReport Clear button keeps the text when the user cancels the confirmation | Pass | 697 |
| NewReport shows a live character counter for the description | Pass | 240 |

### `pages/OtherPages.edges.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Dashboard, edge paths says the dashboard could not be loaded | Pass | 330 |
| Dashboard, edge paths greets without a name while the user is unknown, and waits for missing details | Pass | 418 |
| Dashboard, edge paths says missing details could not be loaded | Pass | 162 |
| Analytics, edge paths says the analytics could not be loaded | Pass | 43 |
| Analytics, edge paths says "report" for one report, and when missing fields could not be loaded | Pass | 166 |
| History, edge paths says the reports could not be loaded | Pass | 137 |
| Login, edge paths confirms a new account after registration | Pass | 128 |
| Login, edge paths says something went wrong when the server cannot be reached | Pass | 1159 |
| Register, edge paths rejects an email that is not an email address | Pass | 1108 |
| Register, edge paths says something went wrong when the server cannot be reached | Pass | 849 |
| NewReport, edge paths shows the server’s reason when it refuses the report | Pass | 1167 |
| NewReport, edge paths says something went wrong when the server cannot be reached | Pass | 1008 |

### `pages/Register.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Register rejects a password under 8 characters before submitting | Pass | 1584 |
| Register shows "Account already exists" when the server returns 409 | Pass | 1488 |
| Register navigates to /login after a successful registration | Pass | 1377 |

### `pages/ReportDetail.edges.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| ReportDetail, edge paths says the report could not be loaded for a failure other than 404 | Pass | 697 |
| ReportDetail, edge paths cannot load a report without an id in the address | Pass | 73 |
| ReportDetail, edge paths links an analysed report to its analysis and its report, and shows its logs | Pass | 1249 |
| ReportDetail, edge paths says something went wrong when a save never reaches the server | Pass | 1245 |
| ReportDetail, edge paths shows Saving… while a save runs, then the server’s reason when it fails | Pass | 846 |
| ReportDetail, edge paths puts the text back and leaves edit mode on Cancel, for a report without logs | Pass | 1421 |

### `pages/ReportDetail.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| ReportDetail shows the report text and a placeholder for unset severity and title | Pass | 967 |
| ReportDetail shows a not-found message for a 404, without revealing whether the id exists | Pass | 104 |
| ReportDetail switches to an editable form pre-filled with the current text | Pass | 1479 |
| ReportDetail saves an edit and returns to view mode | Pass | 2831 |
| ReportDetail deletes the report after confirmation and navigates to history | Pass | 263 |
| ReportDetail does not delete when the user cancels the confirmation | Pass | 273 |

### `pages/TriageReview.edges.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| TriageReview, edge paths says the report could not be loaded for a failure other than 404 | Pass | 591 |
| TriageReview, edge paths cannot load a report without an id in the address | Pass | 25 |
| TriageReview, edge paths names an untitled report and reports each section that fails to load | Pass | 922 |
| TriageReview, edge paths says a changed triage value could not be saved | Pass | 1205 |
| TriageReview, edge paths shows Searching… while a search runs, then the failure in its own words | Pass | 810 |
| TriageReview, edge paths says a duplicate decision could not be saved | Pass | 803 |

### `pages/TriageReview.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| TriageReview asks for analysis first and does not request triage for a Draft report | Pass | 539 |
| TriageReview shows each suggestion in an editable dropdown with its reason | Pass | 729 |
| TriageReview labels priority as a suggestion for the project manager to decide | Pass | 277 |
| TriageReview saves an override and marks it as changed | Pass | 1482 |
| TriageReview runs a search and lists candidates most similar first with their labels | Pass | 1090 |
| TriageReview never says that a report is a duplicate | Pass | 95 |
| TriageReview says plainly when nothing similar was found | Pass | 85 |
| TriageReview shows the server's message when the search is unavailable | Pass | 488 |
| TriageReview records a person confirming a candidate as a duplicate | Pass | 659 |
| TriageReview takes a decision back when the chosen button is clicked again | Pass | 507 |
| TriageReview shows who changed a triage value, from what, to what and when | Pass | 384 |
| TriageReview says so when no triage value has been changed | Pass | 127 |
| TriageReview shows why each candidate looks similar | Pass | 132 |
| TriageReview shows a not-found message for a 404 | Pass | 23 |

### `pages/Welcome.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Welcome introduces the product and offers sign up and sign in to a visitor | Pass | 956 |
| Welcome shows the four steps of the flow in order | Pass | 210 |
| Welcome offers the dashboard to someone already signed in | Pass | 265 |
