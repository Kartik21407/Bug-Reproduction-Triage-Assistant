# GUI Testing Report

**Project:** Bug Reproduction & Triage Assistant (React frontend)
**Run date:** 1 December 2026
**Result:** **231 of 231** GUI tests passed in 29 suites. Coverage of the frontend code is **100%** on statements (3,994), branches (1,029), functions (308) and lines (3,994).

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
| `app/Core.test.tsx` | Entry point, App shell, query retry rule, API client errors, current-user query, admin route | 13 | 13 | 1.12 |
| `components/Attachments.test.tsx` | Attachment picker validation, multipart upload, previews, PDF links, removal, error handling | 18 | 18 | 6.46 |
| `components/Components.test.tsx` | Every shared component on its own: section editor, environment panel, duplicate list, questions, masked items, password field, field card, source panel, report input | 30 | 30 | 4.28 |
| `pages/Admin.edges.test.tsx` | Admin load failures, reactivation, reset to defaults, every import status | 8 | 8 | 4.95 |
| `pages/Admin.test.tsx` | Deactivate accounts, thresholds, import settings (US-03, US-28, US-31) | 7 | 7 | 2.67 |
| `pages/AnalysisReview.edges.test.tsx` | Analysis load failures, error messages, missing fields, environment add/remove | 5 | 5 | 1.53 |
| `pages/AnalysisReview.test.tsx` | Extracted fields, labels, source highlight, steps warning, questions, environment (US-08 to US-14, US-33) | 8 | 8 | 1.87 |
| `pages/Analytics.test.tsx` | Three charts and the empty state (US-29) | 3 | 3 | 0.38 |
| `pages/AppShell.test.tsx` | Navigation, Admin link by role, route guards, sign out (US-01, US-03) | 7 | 7 | 1.45 |
| `pages/Dashboard.test.tsx` | Report counts, recent reports, first-report prompt, missing fields (US-30) | 4 | 4 | 0.99 |
| `pages/GeneratedReport.edges.test.tsx` | Report load failures, every line type, triage edit/reset, failed save and reset, cancel | 11 | 11 | 2.31 |
| `pages/GeneratedReport.test.tsx` | Template, Not provided, links, edit, reset, copy Markdown, warnings, review (US-23 to US-25) | 16 | 16 | 4.92 |
| `pages/GitHubIssue.edges.test.tsx` | Preview failures, warnings, own-report links, network failure on filing | 5 | 5 | 0.52 |
| `pages/GitHubIssue.test.tsx` | Preview, Confirm only, duplicate acknowledgement, double click, failure (US-27) | 7 | 7 | 1.39 |
| `pages/GitHubSettings.edges.test.tsx` | Load failure, blank token, Checking… state, disconnect, repository errors | 6 | 6 | 0.94 |
| `pages/GitHubSettings.test.tsx` | Token entry, hidden token, invalid token, repository list and choice (US-26) | 5 | 5 | 1.97 |
| `pages/History.test.tsx` | List, empty state, debounced search, filters (US-06) | 5 | 5 | 1.43 |
| `pages/Login.test.tsx` | Inline validation, generic error, redirect (US-01) | 3 | 3 | 1.96 |
| `pages/MaskingReview.edges.test.tsx` | Load failures, kept-corrections notice, Analysing… state, undoing choices | 9 | 9 | 1.66 |
| `pages/MaskingReview.test.tsx` | Detected items, nothing detected, restore, manual mask (US-32) | 4 | 4 | 1.17 |
| `pages/NewReport.test.tsx` | Length rules, empty input, submit, Clear with confirmation, counter (US-04, US-05) | 6 | 6 | 3.71 |
| `pages/OtherPages.edges.test.tsx` | Dashboard, Analytics, History, Login, Register and New report failure paths | 12 | 12 | 6.02 |
| `pages/Register.test.tsx` | Password rule, duplicate account, redirect (US-01) | 3 | 3 | 3.10 |
| `pages/ReportDetail.edges.test.tsx` | Load failure, analysed-report links, logs, Saving… state, server message, cancel | 6 | 6 | 1.80 |
| `pages/ReportDetail.test.tsx` | View, 404, edit, save, delete with confirmation (US-07) | 6 | 6 | 1.83 |
| `pages/TriageReview.edges.test.tsx` | Load failures per section, failed override, Searching… state, failed decision | 6 | 6 | 1.40 |
| `pages/TriageReview.test.tsx` | Suggestions, overrides, search, labels, decisions, change log, explanations (US-15 to US-22) | 14 | 14 | 2.19 |
| `pages/Welcome.test.tsx` | Landing page for visitors and signed-in users | 3 | 3 | 0.59 |
| **Total** | | **231** | **231** | **64.63** |

Times are the sum of the tests' own durations. With setup and the jsdom environment, a full run takes about 25 s on 12 CPUs.

## 4. Representative GUI test cases

A selection from the 231 tests, written as test cases. The full list, with every result, is in the [appendix](#appendix-every-gui-test-and-its-result).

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
| Pages | 15 | 2,008/2,008 | 524/524 | 87/87 | 2,008/2,008 |
| Components | 18 | 1,125/1,125 | 248/248 | 58/58 | 1,125/1,125 |
| Layout (shell, guards, navigation) | 5 | 182/182 | 39/39 | 10/10 | 182/182 |
| Hooks (server data) | 10 | 483/483 | 157/157 | 136/136 | 483/483 |
| `lib` (API client, query client, input rules, attachments) | 4 | 134/134 | 59/59 | 15/15 | 134/134 |
| `types` (shared constants) | 1 | 17/17 | — | — | 17/17 |
| **Total** | **56** | **3,994/3,994 (100%)** | **1,029/1,029 (100%)** | **308/308 (100%)** | **3,994/3,994 (100%)** |

## 6. Limits of these tests

- **jsdom is not a browser.** It has no layout, CSS or pixel rendering. Visual problems such as overlapping elements, colour contrast or responsive breakpoints are not caught. Recharts charts render their structure and numbers, not their drawing.
- **One engine.** No cross-browser (Chrome, Firefox, Safari) run was made. An end-to-end browser tool such as Playwright would add both. That is future work.
- **The server is faked.** These tests prove the pages handle each answer correctly, not that the server sends it. The real server is covered by the [system tests](system-and-acceptance-testing.md). Those found three things the pages relied on that the server did not provide (DEF-01 to DEF-03: the triage change log, the duplicate explanation, and the missing-fields list), while the GUI tests for those pages passed. All three were fixed on the server, and no page needed changing.

---

## Appendix: every GUI test and its result

### `ReportDetail.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| ReportDetail frontend tests runs the frontend test suite | Pass | 2 |

### `app/Core.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| main.tsx mounts the app into #root in strict mode | Pass | 511 |
| App sends a visitor with no session to the welcome page | Pass | 485 |
| queryClient never retries an ended session | Pass | 0 |
| queryClient retries any other failure once | Pass | 1 |
| queryClient never retries a mutation | Pass | 0 |
| api uses the first validation message from a 422 | Pass | 1 |
| api falls back to the status text for an empty validation list | Pass | 1 |
| api falls back to the status text for a body without detail | Pass | 1 |
| api falls back to the status text for a body that is not JSON | Pass | 8 |
| api returns nothing for a 204 | Pass | 2 |
| api sends no body for a PATCH or PUT without one, and JSON when given one | Pass | 4 |
| useCurrentUser treats a failure other than 401 as a real error | Pass | 87 |
| AdminRoute shows the admin page to an administrator | Pass | 18 |

### `components/Attachments.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Choosing files on the New report page creates the report, then sends each chosen file to it | Pass | 1574 |
| Choosing files on the New report page keeps the report when a file fails, and says which file and why | Pass | 1198 |
| Choosing files on the New report page sends no file when the report itself is refused | Pass | 1253 |
| Choosing files on the New report page turns away the wrong type, an empty file and one over 4 MB, before anything is sent | Pass | 111 |
| Choosing files on the New report page holds at most five files, then stops offering more | Pass | 79 |
| Choosing files on the New report page removes a chosen file, and Clear removes them all | Pass | 267 |
| Choosing files on the New report page locks the picker while the report is being sent | Pass | 1299 |
| The attachments on a report shows an image as a preview and a PDF as a link, each opening in a new tab | Pass | 72 |
| The attachments on a report says so while loading, when there are none, and when they cannot be loaded | Pass | 25 |
| The attachments on a report says the list could not be loaded | Pass | 38 |
| The attachments on a report uploads a file added here and lists it, reporting any that fail | Pass | 187 |
| The attachments on a report offers no more uploads once a report has five files | Pass | 73 |
| The attachments on a report removes a file only after confirmation | Pass | 139 |
| The attachments on a report says so when a file cannot be removed | Pass | 89 |
| Upload plumbing sends a file as multipart form data and lets the browser set the content type | Pass | 2 |
| Upload plumbing writes sizes the way people read them | Pass | 0 |
| Upload plumbing still answers an ordinary JSON request with a JSON content type | Pass | 1 |
| Attachments on the report page appear under the report itself | Pass | 49 |

### `components/Components.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| ReportSectionEditor saves a triage value chosen from its options | Pass | 620 |
| ReportSectionEditor shows an empty dropdown while triage has not loaded | Pass | 11 |
| ReportSectionEditor saves frequency and the note together under Additional Information | Pass | 637 |
| ReportSectionEditor starts from the stored frequency and note | Pass | 17 |
| ReportSectionEditor starts a list from its items and saves each line trimmed | Pass | 215 |
| ReportSectionEditor starts the environment from its details and saves name: value lines | Pass | 418 |
| ReportSectionEditor rejects the environment line "Chrome" and saves nothing | Pass | 205 |
| ReportSectionEditor rejects the environment line ": Chrome" and saves nothing | Pass | 266 |
| ReportSectionEditor rejects the environment line "browser:" and saves nothing | Pass | 284 |
| ReportSectionEditor saves a single text field, starting from its value | Pass | 187 |
| ReportSectionEditor gives a longer box to other text fields | Pass | 4 |
| ReportSectionEditor shows Saving… and blocks a second save while one is in progress | Pass | 23 |
| ReportSectionEditor cancels without saving | Pass | 54 |
| EnvironmentReviewPanel corrects a detail in place | Pass | 351 |
| EnvironmentReviewPanel removes a detail | Pass | 56 |
| EnvironmentReviewPanel sends anything else about the setup, trimmed, and clears the box | Pass | 481 |
| EnvironmentReviewPanel ignores a blank answer even if the form is submitted | Pass | 9 |
| DuplicateCandidateList says there is nothing to compare against yet | Pass | 14 |
| DuplicateCandidateList shows no explanation when the server sent none | Pass | 11 |
| DuplicateCandidateList lists only matching fields when no key terms are shared | Pass | 39 |
| FollowUpQuestionList names a field it has no label for by its own name, and ignores a blank answer | Pass | 8 |
| MaskedItemList masks a restored item again | Pass | 84 |
| MaskedItemList removes a value the person marked by hand | Pass | 57 |
| MaskedItemList ignores a blank manual value even if the form is submitted | Pass | 7 |
| MissingFieldsList says nothing is missing when every count is zero | Pass | 5 |
| PasswordInput shows and hides the password | Pass | 129 |
| ExtractedFieldCard explains an Inferred value and tolerates no source handler | Pass | 60 |
| ExtractedFieldCard offers no source link without a quote, and no reason for an Inferred value without one | Pass | 6 |
| SourceTextPanel shows the text unhighlighted when the quote is not in it | Pass | 6 |
| ReportInput shows the logs error and counts from zero when values are not set yet | Pass | 12 |

### `pages/Admin.edges.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Admin, edge paths shows the server’s reason when accounts cannot be loaded | Pass | 339 |
| Admin, edge paths falls back to its own words when a section fails before reaching the server | Pass | 731 |
| Admin, edge paths reactivates a deactivated account, and says when that fails | Pass | 281 |
| Admin, edge paths resets customised thresholds to the defaults | Pass | 266 |
| Admin, edge paths says the automatic import is off when no repository is set | Pass | 126 |
| Admin, edge paths shows an import with no recorded run, with the schedule off | Pass | 85 |
| Admin, edge paths shows an import that is running, and the message of its last run | Pass | 70 |
| Admin, edge paths keeps polling while the stored state says an import is running | Pass | 3056 |

### `pages/Admin.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Admin deactivates another account | Pass | 703 |
| Admin offers no way to deactivate your own account | Pass | 97 |
| Admin saves two thresholds between 0 and 1 | Pass | 567 |
| Admin shows the server's reason when thresholds are invalid | Pass | 362 |
| Admin refuses an empty threshold before sending anything | Pass | 245 |
| Admin shows the import progress and starts an import on request | Pass | 146 |
| Admin saves the repository to import from | Pass | 546 |

### `pages/AnalysisReview.edges.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| AnalysisReview, edge paths says the analysis could not be loaded when it fails | Pass | 240 |
| AnalysisReview, edge paths cannot load an analysis without a report id in the address | Pass | 18 |
| AnalysisReview, edge paths shows error messages and what is still missing | Pass | 142 |
| AnalysisReview, edge paths highlights an error message in the original text, then clears it | Pass | 504 |
| AnalysisReview, edge paths removes a detail and adds anything else about the setup | Pass | 629 |

### `pages/AnalysisReview.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| AnalysisReview points to masking review when the report has never been analysed | Pass | 394 |
| AnalysisReview shows extracted fields with their labels | Pass | 95 |
| AnalysisReview shows a review warning when more than seven steps were extracted | Pass | 120 |
| AnalysisReview highlights the source text when View source is clicked | Pass | 258 |
| AnalysisReview answers a follow-up question | Pass | 466 |
| AnalysisReview shows an already-answered question as answered, not as a form | Pass | 41 |
| AnalysisReview corrects an environment detail | Pass | 469 |
| AnalysisReview shows a not-found message for a 404 | Pass | 30 |

### `pages/Analytics.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Analytics shows the three charts with their numbers | Pass | 299 |
| Analytics shows an empty state instead of charts when there are no reports | Pass | 31 |
| Analytics asks for the signed-in user's own numbers only | Pass | 48 |

### `pages/AppShell.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Signed-in shell shows the navigation and the signed-in user | Pass | 470 |
| Signed-in shell hides the Admin link from an ordinary user | Pass | 121 |
| Signed-in shell shows the Admin link to an administrator | Pass | 169 |
| Signed-in shell sends an ordinary user away from the admin page | Pass | 182 |
| Signed-in shell sends a visitor from / to the landing page | Pass | 90 |
| Signed-in shell sends a visitor from a private page to sign in | Pass | 83 |
| Signed-in shell signs out and returns to the landing page | Pass | 331 |

### `pages/Dashboard.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Dashboard counts the reports by where they stand | Pass | 512 |
| Dashboard lists the most recent reports as links with their status | Pass | 196 |
| Dashboard greets a new user with a way to submit their first report | Pass | 148 |
| Dashboard shows the fields most often missing, ranked, with counts | Pass | 134 |

### `pages/GeneratedReport.edges.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| GeneratedReport, edge paths says the report was not found for a 404 | Pass | 168 |
| GeneratedReport, edge paths says the report could not be loaded for any other failure | Pass | 42 |
| GeneratedReport, edge paths cannot load a report without an id in the address | Pass | 49 |
| GeneratedReport, edge paths says the report could not be built when the template fails | Pass | 50 |
| GeneratedReport, edge paths lays out logs, links, numbered steps and notes | Pass | 298 |
| GeneratedReport, edge paths saves a triage value chosen from the report and closes the editor | Pass | 493 |
| GeneratedReport, edge paths resets a changed triage value to its suggestion | Pass | 121 |
| GeneratedReport, edge paths resets a triage section through the report when triage has not loaded | Pass | 142 |
| GeneratedReport, edge paths says a change could not be saved | Pass | 537 |
| GeneratedReport, edge paths says a reset could not be saved and keeps the person’s version | Pass | 167 |
| GeneratedReport, edge paths closes the editor on Cancel without saving | Pass | 241 |

### `pages/GeneratedReport.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| GeneratedReport shows every section of the template in order | Pass | 484 |
| GeneratedReport shows "Not provided" for every missing value | Pass | 74 |
| GeneratedReport shows duplicate candidates as links | Pass | 112 |
| GeneratedReport marks a value that is not confirmed with its label | Pass | 115 |
| GeneratedReport asks for analysis first for a Draft report | Pass | 48 |
| GeneratedReport offers an edit button on every section a person can change | Pass | 414 |
| GeneratedReport saves an edited section and shows the new value | Pass | 1025 |
| GeneratedReport sends each step as its own item | Pass | 969 |
| GeneratedReport asks for name: value lines in the environment editor | Pass | 464 |
| GeneratedReport resets an edited section to the suggestion | Pass | 198 |
| GeneratedReport only offers a reset on a section that was edited | Pass | 122 |
| GeneratedReport copies the Markdown with one click and records the export | Pass | 285 |
| GeneratedReport shows the text to copy by hand when the browser blocks copying | Pass | 223 |
| GeneratedReport warns about what is still missing before sharing | Pass | 87 |
| GeneratedReport marks an analysed report as reviewed | Pass | 252 |
| GeneratedReport links on to filing the report on GitHub | Pass | 52 |

### `pages/GitHubIssue.edges.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| GitHubIssue, edge paths says the report was not found for a 404 | Pass | 118 |
| GitHubIssue, edge paths says the issue could not be prepared for any other failure | Pass | 26 |
| GitHubIssue, edge paths cannot prepare an issue without a report id in the address | Pass | 10 |
| GitHubIssue, edge paths lists what is incomplete, says None for no labels, and links an own report in-app | Pass | 191 |
| GitHubIssue, edge paths says filing failed when the request never reaches the server | Pass | 170 |

### `pages/GitHubIssue.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| GitHubIssue shows the exact title, body and labels that will be sent | Pass | 184 |
| GitHubIssue sends nothing until Confirm is clicked | Pass | 321 |
| GitHubIssue needs a Likely duplicate acknowledged before Confirm | Pass | 329 |
| GitHubIssue cannot be confirmed twice while filing | Pass | 289 |
| GitHubIssue keeps the draft and shows the error when filing fails | Pass | 155 |
| GitHubIssue shows the stored link for a report that was already filed | Pass | 57 |
| GitHubIssue points to GitHub settings when no repository is chosen | Pass | 54 |

### `pages/GitHubSettings.edges.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| GitHubSettings, edge paths says the settings could not be loaded | Pass | 111 |
| GitHubSettings, edge paths ignores a blank token even if the form is submitted | Pass | 50 |
| GitHubSettings, edge paths shows Checking… while GitHub checks the token | Pass | 437 |
| GitHubSettings, edge paths disconnects | Pass | 109 |
| GitHubSettings, edge paths shows why repositories could not be listed | Pass | 44 |
| GitHubSettings, edge paths falls back to its own words when choosing a repository fails before reaching GitHub | Pass | 188 |

### `pages/GitHubSettings.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| GitHubSettings accepts a token, then shows the account and clears the field | Pass | 1353 |
| GitHubSettings keeps the token hidden while it is typed | Pass | 42 |
| GitHubSettings shows a clear error for a token GitHub does not accept | Pass | 216 |
| GitHubSettings lists only the repositories the server returns and saves the choice | Pass | 321 |
| GitHubSettings says so when the token cannot file issues anywhere | Pass | 42 |

### `pages/History.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| History shows the empty state explaining how to create the first report | Pass | 333 |
| History lists reports with severity and status shown, even while unset | Pass | 132 |
| History sends the search term to the API after the debounce delay | Pass | 597 |
| History sends the selected severity and status as filters | Pass | 281 |
| History shows a different empty message when filters produce no matches | Pass | 91 |

### `pages/Login.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Login shows inline errors for an invalid email and an empty password | Pass | 550 |
| Login shows the generic error message on a failed login | Pass | 609 |
| Login navigates to / after a successful login | Pass | 804 |

### `pages/MaskingReview.edges.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| MaskingReview, edge paths says the report was not found for a 404 | Pass | 163 |
| MaskingReview, edge paths says the report could not be checked for any other failure | Pass | 40 |
| MaskingReview, edge paths cannot check a report without an id in the address | Pass | 15 |
| MaskingReview, edge paths lists the corrections ["summary"] that re-analysis keeps | Pass | 48 |
| MaskingReview, edge paths lists the corrections ["steps","workaround"] that re-analysis keeps | Pass | 31 |
| MaskingReview, edge paths lists the corrections ["title","environment","frequency"] that re-analysis keeps | Pass | 28 |
| MaskingReview, edge paths says something went wrong when analysis never reaches the server | Pass | 388 |
| MaskingReview, edge paths shows Analysing… while analysis runs, then the server’s reason when it fails | Pass | 219 |
| MaskingReview, edge paths sends only what is still chosen after a restore and a manual mask are taken back | Pass | 728 |

### `pages/MaskingReview.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| MaskingReview shows the detected items by type | Pass | 178 |
| MaskingReview shows a review is still available when nothing was detected | Pass | 45 |
| MaskingReview marks a detected item as not a secret | Pass | 437 |
| MaskingReview adds and runs analysis with a manually masked value | Pass | 513 |

### `pages/NewReport.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| NewReport shows an inline error and does not submit when the text is too short | Pass | 700 |
| NewReport does not submit empty input | Pass | 101 |
| NewReport submits valid text and shows a confirmation | Pass | 1093 |
| NewReport Clear button empties the box after the user confirms | Pass | 871 |
| NewReport Clear button keeps the text when the user cancels the confirmation | Pass | 677 |
| NewReport shows a live character counter for the description | Pass | 270 |

### `pages/OtherPages.edges.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Dashboard, edge paths says the dashboard could not be loaded | Pass | 172 |
| Dashboard, edge paths greets without a name while the user is unknown, and waits for missing details | Pass | 353 |
| Dashboard, edge paths says missing details could not be loaded | Pass | 119 |
| Analytics, edge paths says the analytics could not be loaded | Pass | 24 |
| Analytics, edge paths says "report" for one report, and when missing fields could not be loaded | Pass | 61 |
| History, edge paths says the reports could not be loaded | Pass | 67 |
| Login, edge paths confirms a new account after registration | Pass | 117 |
| Login, edge paths says something went wrong when the server cannot be reached | Pass | 865 |
| Register, edge paths rejects an email that is not an email address | Pass | 940 |
| Register, edge paths says something went wrong when the server cannot be reached | Pass | 1006 |
| NewReport, edge paths shows the server’s reason when it refuses the report | Pass | 1216 |
| NewReport, edge paths says something went wrong when the server cannot be reached | Pass | 1079 |

### `pages/Register.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Register rejects a password under 8 characters before submitting | Pass | 829 |
| Register shows "Account already exists" when the server returns 409 | Pass | 1173 |
| Register navigates to /login after a successful registration | Pass | 1101 |

### `pages/ReportDetail.edges.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| ReportDetail, edge paths says the report could not be loaded for a failure other than 404 | Pass | 233 |
| ReportDetail, edge paths cannot load a report without an id in the address | Pass | 22 |
| ReportDetail, edge paths links an analysed report to its analysis and its report, and shows its logs | Pass | 256 |
| ReportDetail, edge paths says something went wrong when a save never reaches the server | Pass | 393 |
| ReportDetail, edge paths shows Saving… while a save runs, then the server’s reason when it fails | Pass | 295 |
| ReportDetail, edge paths puts the text back and leaves edit mode on Cancel, for a report without logs | Pass | 605 |

### `pages/ReportDetail.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| ReportDetail shows the report text and a placeholder for unset severity and title | Pass | 208 |
| ReportDetail shows a not-found message for a 404, without revealing whether the id exists | Pass | 39 |
| ReportDetail switches to an editable form pre-filled with the current text | Pass | 290 |
| ReportDetail saves an edit and returns to view mode | Pass | 1063 |
| ReportDetail deletes the report after confirmation and navigates to history | Pass | 150 |
| ReportDetail does not delete when the user cancels the confirmation | Pass | 83 |

### `pages/TriageReview.edges.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| TriageReview, edge paths says the report could not be loaded for a failure other than 404 | Pass | 185 |
| TriageReview, edge paths cannot load a report without an id in the address | Pass | 15 |
| TriageReview, edge paths names an untitled report and reports each section that fails to load | Pass | 205 |
| TriageReview, edge paths says a changed triage value could not be saved | Pass | 456 |
| TriageReview, edge paths shows Searching… while a search runs, then the failure in its own words | Pass | 278 |
| TriageReview, edge paths says a duplicate decision could not be saved | Pass | 258 |

### `pages/TriageReview.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| TriageReview asks for analysis first and does not request triage for a Draft report | Pass | 144 |
| TriageReview shows each suggestion in an editable dropdown with its reason | Pass | 183 |
| TriageReview labels priority as a suggestion for the project manager to decide | Pass | 137 |
| TriageReview saves an override and marks it as changed | Pass | 517 |
| TriageReview runs a search and lists candidates most similar first with their labels | Pass | 303 |
| TriageReview never says that a report is a duplicate | Pass | 81 |
| TriageReview says plainly when nothing similar was found | Pass | 61 |
| TriageReview shows the server's message when the search is unavailable | Pass | 131 |
| TriageReview records a person confirming a candidate as a duplicate | Pass | 195 |
| TriageReview takes a decision back when the chosen button is clicked again | Pass | 133 |
| TriageReview shows who changed a triage value, from what, to what and when | Pass | 166 |
| TriageReview says so when no triage value has been changed | Pass | 58 |
| TriageReview shows why each candidate looks similar | Pass | 60 |
| TriageReview shows a not-found message for a 404 | Pass | 20 |

### `pages/Welcome.test.tsx`

| Test | Result | Time (ms) |
|---|---|---:|
| Welcome introduces the product and offers sign up and sign in to a visitor | Pass | 390 |
| Welcome shows the four steps of the flow in order | Pass | 95 |
| Welcome offers the dashboard to someone already signed in | Pass | 109 |
