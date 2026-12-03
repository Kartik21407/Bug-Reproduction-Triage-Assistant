# GUI Testing Report

**Project:** Bug Reproduction & Triage Assistant (React frontend)
**Run date:** 3 December 2026
**Result:** **261 of 261** GUI tests passed in 30 suites. Coverage of the frontend code is **100%** on statements (4,084), branches (1,059), functions (311) and lines (4,084).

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

Run with `cd frontend && npm test` (all suites), or `npm run test:coverage` for the coverage report. The coverage run fails below 100% on any of the four measures.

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
| `app/Core.test.tsx` | Entry point, App shell, query retry rule, API client errors, current-user query, admin route | 13 | 13 | 0.56 |
| `components/Attachments.test.tsx` | Attachment picker validation, multipart upload, previews, PDF links, removal, error handling | 18 | 18 | 5.94 |
| `components/Components.test.tsx` | Every shared component on its own: section editor, environment panel, duplicate list, questions, masked items, password field, field card, source panel, report input | 30 | 30 | 3.65 |
| `pages/Admin.edges.test.tsx` | Admin load failures, reactivation, reset to defaults, every import status | 8 | 8 | 4.11 |
| `pages/Admin.test.tsx` | Deactivate accounts, thresholds, import settings (US-03, US-28, US-31) | 7 | 7 | 1.86 |
| `pages/AnalysisReview.edges.test.tsx` | Analysis load failures, error messages, missing fields, environment add/remove | 5 | 5 | 0.98 |
| `pages/AnalysisReview.test.tsx` | Extracted fields, labels, source highlight, steps warning, questions, environment (US-08 to US-14, US-33) | 8 | 8 | 1.19 |
| `pages/Analytics.test.tsx` | Three charts and the empty state (US-29) | 3 | 3 | 0.37 |
| `pages/AppShell.test.tsx` | Navigation, Admin link by role, route guards, sign out (US-01, US-03) | 7 | 7 | 1.03 |
| `pages/Dashboard.test.tsx` | Report counts, recent reports, first-report prompt, missing fields (US-30) | 4 | 4 | 0.59 |
| `pages/GeneratedReport.edges.test.tsx` | Report load failures, every line type, triage edit/reset, failed save and reset, cancel | 11 | 11 | 1.62 |
| `pages/GeneratedReport.test.tsx` | Template, Not provided, links, edit, reset, copy Markdown, warnings, review (US-23 to US-25) | 16 | 16 | 3.60 |
| `pages/GitHubIssue.edges.test.tsx` | Preview failures, warnings, own-report links, network failure on filing | 5 | 5 | 0.37 |
| `pages/GitHubIssue.test.tsx` | Preview, Confirm only, duplicate acknowledgement, double click, failure (US-27) | 7 | 7 | 0.88 |
| `pages/GitHubNavigation.test.tsx` | Change link from filing to GitHub settings and the way back, safe return paths, no saving while a typed token is not connected | 19 | 19 | 1.27 |
| `pages/GitHubSettings.edges.test.tsx` | Load failure, blank token, Checking… state, disconnect, repository errors | 6 | 6 | 0.86 |
| `pages/GitHubSettings.test.tsx` | Token entry, hidden token, invalid token, repository list and choice (US-26) | 5 | 5 | 1.81 |
| `pages/History.test.tsx` | List, empty state, debounced search, filters (US-06) | 5 | 5 | 1.14 |
| `pages/Login.test.tsx` | Inline validation, generic error, redirect (US-01) | 3 | 3 | 2.00 |
| `pages/MaskingReview.edges.test.tsx` | Load failures, kept-corrections notice, Analysing… state, undoing choices | 9 | 9 | 1.06 |
| `pages/MaskingReview.test.tsx` | Detected items, nothing detected, restore, manual mask (US-32) | 4 | 4 | 0.94 |
| `pages/NewReport.test.tsx` | Length rules, empty input, submit, Clear with confirmation, counter (US-04, US-05) | 6 | 6 | 3.21 |
| `pages/OtherPages.edges.test.tsx` | Dashboard, Analytics, History, Login, Register and New report failure paths | 12 | 12 | 5.59 |
| `pages/Register.test.tsx` | Password length, easily guessed passwords (common, repeated or straight runs, email name), server's reason, duplicate account, redirect (US-01) | 14 | 14 | 5.43 |
| `pages/ReportDetail.edges.test.tsx` | Load failure, analysed-report links, logs, Saving… state, server message, cancel | 6 | 6 | 1.30 |
| `pages/ReportDetail.test.tsx` | View, 404, edit, save, delete with confirmation (US-07) | 6 | 6 | 1.59 |
| `pages/TriageReview.edges.test.tsx` | Load failures per section, failed override, Searching… state, failed decision | 6 | 6 | 0.81 |
| `pages/TriageReview.test.tsx` | Suggestions, overrides, search, labels, decisions, change log, explanations (US-15 to US-22) | 14 | 14 | 1.25 |
| `pages/Welcome.test.tsx` | Landing page for visitors and signed-in users | 3 | 3 | 0.23 |
| **Total** | | **261** | **261** | **55.23** |

Times are the sum of the tests' own durations. With setup and the jsdom environment, a full run takes about 25 s on 12 CPUs.

## 4. Representative GUI test cases

A selection from the 261 tests, written as test cases. The full list, with every result, is in the [appendix](#appendix-every-gui-test-and-its-result).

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
| GT-31 | Register | US-01 c1, NFR-03 | Enter `12345678` as the password, submit | "This password is too common…"; nothing sent to the server | Pass |
| GT-32 | GitHub issue, GitHub settings | US-26, US-27 | Click "Change repository or token", choose a repository, save | "Saved." and a link back to filing the same report; a return address off the app is ignored | Pass |

## 5. Coverage by area

| Area | Files | Statements | Branches | Functions | Lines |
|---|---:|---:|---:|---:|---:|
| App entry and routes (`main.tsx`, `App.tsx`, `router.tsx`) | 3 | 45/45 | 2/2 | 2/2 | 45/45 |
| Pages | 15 | 2,054/2,054 | 536/536 | 87/87 | 2,054/2,054 |
| Components | 18 | 1,125/1,125 | 248/248 | 58/58 | 1,125/1,125 |
| Layout (shell, guards, navigation) | 5 | 182/182 | 39/39 | 10/10 | 182/182 |
| Hooks (server data) | 10 | 483/483 | 157/157 | 136/136 | 483/483 |
| `lib` (API client, query client, input rules, attachments, return path, password rules) | 6 | 178/178 | 77/77 | 18/18 | 178/178 |
| `types` (shared constants) | 1 | 17/17 | — | — | 17/17 |
| **Total** | **58** | **4,084/4,084 (100%)** | **1,059/1,059 (100%)** | **311/311 (100%)** | **4,084/4,084 (100%)** |

## 6. Limits of these tests

- **jsdom is not a browser.** It has no layout, CSS or pixel rendering. Visual problems such as overlapping elements, colour contrast or responsive breakpoints are not caught. Recharts charts render their structure and numbers, not their drawing.
- **One engine.** No cross-browser (Chrome, Firefox, Safari) run was made. An end-to-end browser tool such as Playwright would add both. That is future work.
- **The server is faked.** These tests prove the pages handle each answer correctly, not that the server sends it. The real server is covered by the [system tests](system-and-acceptance-testing.md). Those found three things the pages relied on that the server did not provide (DEF-01 to DEF-03: the triage change log, the duplicate explanation, and the missing-fields list), while the GUI tests for those pages passed. All three were fixed on the server, and no page needed changing.

---

## Appendix: every GUI test and its result

### `ReportDetail.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| ReportDetail frontend tests runs the frontend test suite | Pass | 1 |

### `app/Core.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| main.tsx mounts the app into #root in strict mode | Pass | 259 |
| App sends a visitor with no session to the welcome page | Pass | 301 |
| queryClient never retries an ended session | Pass | 1 |
| queryClient retries any other failure once | Pass | 1 |
| queryClient never retries a mutation | Pass | 13 |
| api uses the first validation message from a 422 | Pass | 1 |
| api falls back to the status text for an empty validation list | Pass | 1 |
| api falls back to the status text for a body without detail | Pass | 1 |
| api falls back to the status text for a body that is not JSON | Pass | 1 |
| api returns nothing for a 204 | Pass | 1 |
| api sends no body for a PATCH or PUT without one, and JSON when given one | Pass | 2 |
| useCurrentUser treats a failure other than 401 as a real error | Pass | 79 |
| AdminRoute shows the admin page to an administrator | Pass | 10 |

### `components/Attachments.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Choosing files on the New report page creates the report, then sends each chosen file to it | Pass | 1418 |
| Choosing files on the New report page keeps the report when a file fails, and says which file and why | Pass | 1142 |
| Choosing files on the New report page sends no file when the report itself is refused | Pass | 1104 |
| Choosing files on the New report page turns away the wrong type, an empty file and one over 4 MB, before anything is sent | Pass | 172 |
| Choosing files on the New report page holds at most five files, then stops offering more | Pass | 70 |
| Choosing files on the New report page removes a chosen file, and Clear removes them all | Pass | 237 |
| Choosing files on the New report page locks the picker while the report is being sent | Pass | 1228 |
| The attachments on a report shows an image as a preview and a PDF as a link, each opening in a new tab | Pass | 53 |
| The attachments on a report says so while loading, when there are none, and when they cannot be loaded | Pass | 22 |
| The attachments on a report says the list could not be loaded | Pass | 13 |
| The attachments on a report uploads a file added here and lists it, reporting any that fail | Pass | 154 |
| The attachments on a report offers no more uploads once a report has five files | Pass | 22 |
| The attachments on a report removes a file only after confirmation | Pass | 130 |
| The attachments on a report says so when a file cannot be removed | Pass | 99 |
| Upload plumbing sends a file as multipart form data and lets the browser set the content type | Pass | 2 |
| Upload plumbing writes sizes the way people read them | Pass | 2 |
| Upload plumbing still answers an ordinary JSON request with a JSON content type | Pass | 1 |
| Attachments on the report page appear under the report itself | Pass | 59 |

### `components/Components.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| ReportSectionEditor saves a triage value chosen from its options | Pass | 397 |
| ReportSectionEditor shows an empty dropdown while triage has not loaded | Pass | 13 |
| ReportSectionEditor saves frequency and the note together under Additional Information | Pass | 588 |
| ReportSectionEditor starts from the stored frequency and note | Pass | 11 |
| ReportSectionEditor starts a list from its items and saves each line trimmed | Pass | 252 |
| ReportSectionEditor starts the environment from its details and saves name: value lines | Pass | 376 |
| ReportSectionEditor rejects the environment line "Chrome" and saves nothing | Pass | 200 |
| ReportSectionEditor rejects the environment line ": Chrome" and saves nothing | Pass | 235 |
| ReportSectionEditor rejects the environment line "browser:" and saves nothing | Pass | 260 |
| ReportSectionEditor saves a single text field, starting from its value | Pass | 189 |
| ReportSectionEditor gives a longer box to other text fields | Pass | 5 |
| ReportSectionEditor shows Saving… and blocks a second save while one is in progress | Pass | 12 |
| ReportSectionEditor cancels without saving | Pass | 62 |
| EnvironmentReviewPanel corrects a detail in place | Pass | 362 |
| EnvironmentReviewPanel removes a detail | Pass | 59 |
| EnvironmentReviewPanel sends anything else about the setup, trimmed, and clears the box | Pass | 392 |
| EnvironmentReviewPanel ignores a blank answer even if the form is submitted | Pass | 8 |
| DuplicateCandidateList says there is nothing to compare against yet | Pass | 9 |
| DuplicateCandidateList shows no explanation when the server sent none | Pass | 13 |
| DuplicateCandidateList lists only matching fields when no key terms are shared | Pass | 29 |
| FollowUpQuestionList names a field it has no label for by its own name, and ignores a blank answer | Pass | 8 |
| MaskedItemList masks a restored item again | Pass | 41 |
| MaskedItemList removes a value the person marked by hand | Pass | 78 |
| MaskedItemList ignores a blank manual value even if the form is submitted | Pass | 5 |
| MissingFieldsList says nothing is missing when every count is zero | Pass | 3 |
| PasswordInput shows and hides the password | Pass | 102 |
| ExtractedFieldCard explains an Inferred value and tolerates no source handler | Pass | 47 |
| ExtractedFieldCard offers no source link without a quote, and no reason for an Inferred value without one | Pass | 4 |
| SourceTextPanel shows the text unhighlighted when the quote is not in it | Pass | 3 |
| ReportInput shows the logs error and counts from zero when values are not set yet | Pass | 7 |

### `pages/Admin.edges.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Admin, edge paths shows the server’s reason when accounts cannot be loaded | Pass | 241 |
| Admin, edge paths falls back to its own words when a section fails before reaching the server | Pass | 355 |
| Admin, edge paths reactivates a deactivated account, and says when that fails | Pass | 125 |
| Admin, edge paths resets customised thresholds to the defaults | Pass | 205 |
| Admin, edge paths says the automatic import is off when no repository is set | Pass | 61 |
| Admin, edge paths shows an import with no recorded run, with the schedule off | Pass | 42 |
| Admin, edge paths shows an import that is running, and the message of its last run | Pass | 45 |
| Admin, edge paths keeps polling while the stored state says an import is running | Pass | 3058 |

### `pages/Admin.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Admin deactivates another account | Pass | 440 |
| Admin offers no way to deactivate your own account | Pass | 50 |
| Admin saves two thresholds between 0 and 1 | Pass | 517 |
| Admin shows the server's reason when thresholds are invalid | Pass | 272 |
| Admin refuses an empty threshold before sending anything | Pass | 170 |
| Admin shows the import progress and starts an import on request | Pass | 108 |
| Admin saves the repository to import from | Pass | 485 |

### `pages/AnalysisReview.edges.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| AnalysisReview, edge paths says the analysis could not be loaded when it fails | Pass | 105 |
| AnalysisReview, edge paths cannot load an analysis without a report id in the address | Pass | 17 |
| AnalysisReview, edge paths shows error messages and what is still missing | Pass | 98 |
| AnalysisReview, edge paths highlights an error message in the original text, then clears it | Pass | 335 |
| AnalysisReview, edge paths removes a detail and adds anything else about the setup | Pass | 466 |

### `pages/AnalysisReview.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| AnalysisReview points to masking review when the report has never been analysed | Pass | 166 |
| AnalysisReview shows extracted fields with their labels | Pass | 86 |
| AnalysisReview shows a review warning when more than seven steps were extracted | Pass | 64 |
| AnalysisReview highlights the source text when View source is clicked | Pass | 186 |
| AnalysisReview answers a follow-up question | Pass | 330 |
| AnalysisReview shows an already-answered question as answered, not as a form | Pass | 28 |
| AnalysisReview corrects an environment detail | Pass | 371 |
| AnalysisReview shows a not-found message for a 404 | Pass | 20 |

### `pages/Analytics.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Analytics shows the three charts with their numbers | Pass | 237 |
| Analytics shows an empty state instead of charts when there are no reports | Pass | 19 |
| Analytics asks for the signed-in user's own numbers only | Pass | 27 |

### `pages/AppShell.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Signed-in shell shows the navigation and the signed-in user | Pass | 286 |
| Signed-in shell hides the Admin link from an ordinary user | Pass | 90 |
| Signed-in shell shows the Admin link to an administrator | Pass | 103 |
| Signed-in shell sends an ordinary user away from the admin page | Pass | 157 |
| Signed-in shell sends a visitor from / to the landing page | Pass | 74 |
| Signed-in shell sends a visitor from a private page to sign in | Pass | 73 |
| Signed-in shell signs out and returns to the landing page | Pass | 187 |

### `pages/Dashboard.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Dashboard counts the reports by where they stand | Pass | 319 |
| Dashboard lists the most recent reports as links with their status | Pass | 175 |
| Dashboard greets a new user with a way to submit their first report | Pass | 129 |
| Dashboard shows the fields most often missing, ranked, with counts | Pass | 110 |

### `pages/GeneratedReport.edges.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| GeneratedReport, edge paths says the report was not found for a 404 | Pass | 97 |
| GeneratedReport, edge paths says the report could not be loaded for any other failure | Pass | 41 |
| GeneratedReport, edge paths cannot load a report without an id in the address | Pass | 26 |
| GeneratedReport, edge paths says the report could not be built when the template fails | Pass | 44 |
| GeneratedReport, edge paths lays out logs, links, numbered steps and notes | Pass | 236 |
| GeneratedReport, edge paths saves a triage value chosen from the report and closes the editor | Pass | 406 |
| GeneratedReport, edge paths resets a changed triage value to its suggestion | Pass | 131 |
| GeneratedReport, edge paths resets a triage section through the report when triage has not loaded | Pass | 91 |
| GeneratedReport, edge paths says a change could not be saved | Pass | 411 |
| GeneratedReport, edge paths says a reset could not be saved and keeps the person’s version | Pass | 122 |
| GeneratedReport, edge paths closes the editor on Cancel without saving | Pass | 175 |

### `pages/GeneratedReport.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| GeneratedReport shows every section of the template in order | Pass | 399 |
| GeneratedReport shows "Not provided" for every missing value | Pass | 51 |
| GeneratedReport shows duplicate candidates as links | Pass | 68 |
| GeneratedReport marks a value that is not confirmed with its label | Pass | 99 |
| GeneratedReport asks for analysis first for a Draft report | Pass | 33 |
| GeneratedReport offers an edit button on every section a person can change | Pass | 285 |
| GeneratedReport saves an edited section and shows the new value | Pass | 872 |
| GeneratedReport sends each step as its own item | Pass | 775 |
| GeneratedReport asks for name: value lines in the environment editor | Pass | 516 |
| GeneratedReport resets an edited section to the suggestion | Pass | 160 |
| GeneratedReport only offers a reset on a section that was edited | Pass | 90 |
| GeneratedReport copies the Markdown with one click and records the export | Pass | 253 |
| GeneratedReport shows the text to copy by hand when the browser blocks copying | Pass | 154 |
| GeneratedReport warns about what is still missing before sharing | Pass | 32 |
| GeneratedReport marks an analysed report as reviewed | Pass | 139 |
| GeneratedReport links on to filing the report on GitHub | Pass | 60 |

### `pages/GitHubIssue.edges.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| GitHubIssue, edge paths says the report was not found for a 404 | Pass | 106 |
| GitHubIssue, edge paths says the issue could not be prepared for any other failure | Pass | 25 |
| GitHubIssue, edge paths cannot prepare an issue without a report id in the address | Pass | 8 |
| GitHubIssue, edge paths lists what is incomplete, says None for no labels, and links an own report in-app | Pass | 157 |
| GitHubIssue, edge paths says filing failed when the request never reaches the server | Pass | 141 |

### `pages/GitHubIssue.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| GitHubIssue shows the exact title, body and labels that will be sent | Pass | 130 |
| GitHubIssue sends nothing until Confirm is clicked | Pass | 235 |
| GitHubIssue needs a Likely duplicate acknowledged before Confirm | Pass | 194 |
| GitHubIssue cannot be confirmed twice while filing | Pass | 206 |
| GitHubIssue keeps the draft and shows the error when filing fails | Pass | 138 |
| GitHubIssue shows the stored link for a report that was already filed | Pass | 45 |
| GitHubIssue points to GitHub settings when no repository is chosen | Pass | 54 |

### `pages/GitHubNavigation.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| The way to GitHub settings from filing a report links the repository to GitHub and offers to change it, coming back here | Pass | 202 |
| The way to GitHub settings from filing a report asks for a repository when none is chosen | Pass | 45 |
| The way to GitHub settings from filing a report offers no change once the report has been filed | Pass | 42 |
| The way to GitHub settings from filing a report points to settings, and back, when GitHub refuses the filing | Pass | 114 |
| Coming back from GitHub settings offers the way back to the report it was opened from | Pass | 49 |
| Coming back from GitHub settings shows only Home when opened from the menu | Pass | 32 |
| Coming back from GitHub settings never sends anyone off the app, whatever the address says | Pass | 27 |
| Coming back from GitHub settings says it saved and offers to continue filing after a repository is chosen | Pass | 234 |
| Coming back from GitHub settings will not save a repository while a new token is typed but not connected | Pass | 488 |
| safeReturnPath accepts /reports/r1/github as /reports/r1/github | Pass | 0 |
| safeReturnPath accepts /reports/0f3a-77 as /reports/0f3a-77 | Pass | 0 |
| safeReturnPath accepts null as null | Pass | 0 |
| safeReturnPath accepts  as null | Pass | 0 |
| safeReturnPath accepts https://evil.example as null | Pass | 0 |
| safeReturnPath accepts //evil.example as null | Pass | 0 |
| safeReturnPath accepts /reports/r1/github?x=1 as null | Pass | 0 |
| safeReturnPath accepts /admin as null | Pass | 0 |
| safeReturnPath accepts javascript:alert(1) as null | Pass | 0 |
| safeReturnPath builds the settings address that comes back to a path | Pass | 0 |

### `pages/GitHubSettings.edges.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| GitHubSettings, edge paths says the settings could not be loaded | Pass | 134 |
| GitHubSettings, edge paths ignores a blank token even if the form is submitted | Pass | 63 |
| GitHubSettings, edge paths shows Checking… while GitHub checks the token | Pass | 415 |
| GitHubSettings, edge paths disconnects | Pass | 140 |
| GitHubSettings, edge paths shows why repositories could not be listed | Pass | 48 |
| GitHubSettings, edge paths falls back to its own words when choosing a repository fails before reaching GitHub | Pass | 260 |

### `pages/GitHubSettings.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| GitHubSettings accepts a token, then shows the account and clears the field | Pass | 1079 |
| GitHubSettings keeps the token hidden while it is typed | Pass | 16 |
| GitHubSettings shows a clear error for a token GitHub does not accept | Pass | 203 |
| GitHubSettings lists only the repositories the server returns and saves the choice | Pass | 249 |
| GitHubSettings says so when the token cannot file issues anywhere | Pass | 47 |

### `pages/History.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| History shows the empty state explaining how to create the first report | Pass | 246 |
| History lists reports with severity and status shown, even while unset | Pass | 62 |
| History sends the search term to the API after the debounce delay | Pass | 551 |
| History sends the selected severity and status as filters | Pass | 223 |
| History shows a different empty message when filters produce no matches | Pass | 125 |

### `pages/Login.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Login shows inline errors for an invalid email and an empty password | Pass | 430 |
| Login shows the generic error message on a failed login | Pass | 606 |
| Login navigates to / after a successful login | Pass | 859 |

### `pages/MaskingReview.edges.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| MaskingReview, edge paths says the report was not found for a 404 | Pass | 116 |
| MaskingReview, edge paths says the report could not be checked for any other failure | Pass | 14 |
| MaskingReview, edge paths cannot check a report without an id in the address | Pass | 24 |
| MaskingReview, edge paths lists the corrections ["summary"] that re-analysis keeps | Pass | 58 |
| MaskingReview, edge paths lists the corrections ["steps","workaround"] that re-analysis keeps | Pass | 27 |
| MaskingReview, edge paths lists the corrections ["title","environment","frequency"] that re-analysis keeps | Pass | 34 |
| MaskingReview, edge paths says something went wrong when analysis never reaches the server | Pass | 203 |
| MaskingReview, edge paths shows Analysing… while analysis runs, then the server’s reason when it fails | Pass | 156 |
| MaskingReview, edge paths sends only what is still chosen after a restore and a manual mask are taken back | Pass | 620 |

### `pages/MaskingReview.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| MaskingReview shows the detected items by type | Pass | 186 |
| MaskingReview shows a review is still available when nothing was detected | Pass | 35 |
| MaskingReview marks a detected item as not a secret | Pass | 212 |
| MaskingReview adds and runs analysis with a manually masked value | Pass | 456 |

### `pages/NewReport.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| NewReport shows an inline error and does not submit when the text is too short | Pass | 631 |
| NewReport does not submit empty input | Pass | 89 |
| NewReport submits valid text and shows a confirmation | Pass | 1040 |
| NewReport Clear button empties the box after the user confirms | Pass | 748 |
| NewReport Clear button keeps the text when the user cancels the confirmation | Pass | 652 |
| NewReport shows a live character counter for the description | Pass | 234 |

### `pages/OtherPages.edges.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Dashboard, edge paths says the dashboard could not be loaded | Pass | 107 |
| Dashboard, edge paths greets without a name while the user is unknown, and waits for missing details | Pass | 164 |
| Dashboard, edge paths says missing details could not be loaded | Pass | 40 |
| Analytics, edge paths says the analytics could not be loaded | Pass | 26 |
| Analytics, edge paths says "report" for one report, and when missing fields could not be loaded | Pass | 68 |
| History, edge paths says the reports could not be loaded | Pass | 59 |
| Login, edge paths confirms a new account after registration | Pass | 53 |
| Login, edge paths says something went wrong when the server cannot be reached | Pass | 634 |
| Register, edge paths rejects an email that is not an email address | Pass | 1072 |
| Register, edge paths says something went wrong when the server cannot be reached | Pass | 1142 |
| NewReport, edge paths shows the server’s reason when it refuses the report | Pass | 1197 |
| NewReport, edge paths says something went wrong when the server cannot be reached | Pass | 1216 |

### `pages/Register.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Register rejects a password under 8 characters before submitting | Pass | 845 |
| Register refuses a common password before sending anything | Pass | 822 |
| Register shows the server's reason when it refuses the password | Pass | 1141 |
| Register shows "Account already exists" when the server returns 409 | Pass | 1567 |
| Register navigates to /login after a successful registration | Pass | 1297 |
| passwordProblem 12345678 for weak@example.com gives This password is too common. Choose one that is harder to guess. | Pass | 1 |
| passwordProblem PassWord123 for weak@example.com gives This password is too common. Choose one that is harder to guess. | Pass | 1 |
| passwordProblem aaaaaaaa for weak@example.com gives This password is too easy to guess. Avoid runs like aaaaaaaa or 12345678. | Pass | 0 |
| passwordProblem lmnopqrs for weak@example.com gives This password is too easy to guess. Avoid runs like aaaaaaaa or 12345678. | Pass | 1 |
| passwordProblem 98765432 for weak@example.com gives This password is too easy to guess. Avoid runs like aaaaaaaa or 12345678. | Pass | 0 |
| passwordProblem Kartik.Shah2026 for kartik.shah@example.com gives The password must not contain the name part of your email address. | Pass | 0 |
| passwordProblem blue-river-42-lamp for weak@example.com gives null | Pass | 0 |
| passwordProblem 13572468 for weak@example.com gives null | Pass | 0 |
| passwordProblem lab-coat-mornings for ab@example.com gives null | Pass | 0 |

### `pages/ReportDetail.edges.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| ReportDetail, edge paths says the report could not be loaded for a failure other than 404 | Pass | 144 |
| ReportDetail, edge paths cannot load a report without an id in the address | Pass | 18 |
| ReportDetail, edge paths links an analysed report to its analysis and its report, and shows its logs | Pass | 179 |
| ReportDetail, edge paths says something went wrong when a save never reaches the server | Pass | 257 |
| ReportDetail, edge paths shows Saving… while a save runs, then the server’s reason when it fails | Pass | 245 |
| ReportDetail, edge paths puts the text back and leaves edit mode on Cancel, for a report without logs | Pass | 496 |

### `pages/ReportDetail.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| ReportDetail shows the report text and a placeholder for unset severity and title | Pass | 228 |
| ReportDetail shows a not-found message for a 404, without revealing whether the id exists | Pass | 37 |
| ReportDetail switches to an editable form pre-filled with the current text | Pass | 297 |
| ReportDetail saves an edit and returns to view mode | Pass | 956 |
| ReportDetail deletes the report after confirmation and navigates to history | Pass | 153 |
| ReportDetail does not delete when the user cancels the confirmation | Pass | 122 |

### `pages/TriageReview.edges.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| TriageReview, edge paths says the report could not be loaded for a failure other than 404 | Pass | 99 |
| TriageReview, edge paths cannot load a report without an id in the address | Pass | 25 |
| TriageReview, edge paths names an untitled report and reports each section that fails to load | Pass | 159 |
| TriageReview, edge paths says a changed triage value could not be saved | Pass | 175 |
| TriageReview, edge paths shows Searching… while a search runs, then the failure in its own words | Pass | 194 |
| TriageReview, edge paths says a duplicate decision could not be saved | Pass | 144 |

### `pages/TriageReview.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| TriageReview asks for analysis first and does not request triage for a Draft report | Pass | 145 |
| TriageReview shows each suggestion in an editable dropdown with its reason | Pass | 78 |
| TriageReview labels priority as a suggestion for the project manager to decide | Pass | 55 |
| TriageReview saves an override and marks it as changed | Pass | 272 |
| TriageReview runs a search and lists candidates most similar first with their labels | Pass | 190 |
| TriageReview never says that a report is a duplicate | Pass | 38 |
| TriageReview says plainly when nothing similar was found | Pass | 28 |
| TriageReview shows the server's message when the search is unavailable | Pass | 108 |
| TriageReview records a person confirming a candidate as a duplicate | Pass | 159 |
| TriageReview takes a decision back when the chosen button is clicked again | Pass | 91 |
| TriageReview shows who changed a triage value, from what, to what and when | Pass | 81 |
| TriageReview says so when no triage value has been changed | Pass | 42 |
| TriageReview shows why each candidate looks similar | Pass | 39 |
| TriageReview shows a not-found message for a 404 | Pass | 30 |

### `pages/Welcome.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Welcome introduces the product and offers sign up and sign in to a visitor | Pass | 176 |
| Welcome shows the four steps of the flow in order | Pass | 31 |
| Welcome offers the dashboard to someone already signed in | Pass | 52 |
