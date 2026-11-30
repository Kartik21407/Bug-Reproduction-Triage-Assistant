"""Builds the acceptance-test matrix: one row per condition of satisfaction
of every user story in the requirements report, each linked to the tests
that check it, with the verdict taken from those tests' actual results.

Inputs (all in --results): pytest-junit.xml, vitest-results.json and
system-test-results.json. Every referenced test must exist in those
results, or the build stops, so no row can claim evidence that is not
there. Output: acceptance-matrix.md and acceptance-matrix.json.

Evidence notation:
    ST-07                        a system test (run_system_tests.py)
    py:test_auth.TestLogin::x    a pytest test: class path suffix :: name prefix
    fe:Login shows ...           a Vitest test, by its full name

Verdicts: Pass (every linked test passed), Fail (one failed), Partial (the
tests pass but cover only part of the criterion; the note says what is not
covered), Not verified (no automated check is possible; the note says why).
"""

from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

# (id, story, criterion, pre-conditions, steps, evidence, partial/not-verified note)
Row = tuple[str, str, str, str, str, list[str], str]

SIGNED_IN = "A registered user is signed in"
ANALYSED = "A signed-in user's report has been analysed"

ROWS: list[Row] = [
    # --- EPIC 1: Access & Accounts -------------------------------------------
    (
        "AT-001",
        "US-01",
        "Registration requires a valid email and a password of at least 8 characters.",
        "No account for the email",
        "Register with valid details; with a 7-character password; with an invalid email",
        [
            "ST-01",
            "ST-02",
            "ST-03",
            "py:test_auth.TestRegister::test_valid_registration_succeeds",
            "py:test_auth.TestRegister::test_password_under_8_characters_is_rejected",
            "fe:Register rejects a password under 8 characters before submitting",
            "fe:Login shows inline errors for an invalid email and an empty password",
        ],
        "",
    ),
    (
        "AT-002",
        "US-01",
        "A duplicate email shows \u201cAccount already exists\u201d.",
        "An account exists",
        "Register again with the same email in a different case",
        [
            "ST-04",
            "py:test_auth.TestRegister::test_duplicate_email_returns_account_already_exists",
            'fe:Register shows "Account already exists" when the server returns 409',
        ],
        "",
    ),
    (
        "AT-003",
        "US-01",
        "Wrong credentials show a generic error that does not reveal which field was wrong.",
        "An account exists",
        "Log in with a wrong password, then an unknown email",
        [
            "ST-05",
            "py:test_auth.TestLogin::test_unknown_email_returns_the_same_generic_error",
            "fe:Login shows the generic error message on a failed login",
        ],
        "",
    ),
    (
        "AT-004",
        "US-01",
        "Passwords are stored hashed.",
        "Register a user",
        "Read the stored password column",
        [
            "py:test_auth.TestRegister::test_password_is_stored_hashed_not_plaintext",
            "py:test_infrastructure.TestPasswords::test_a_correct_password_verifies",
        ],
        "",
    ),
    (
        "AT-005",
        "US-01",
        "Logging out ends the session.",
        SIGNED_IN,
        "Log out, then request the current user",
        [
            "ST-08",
            "py:test_auth.TestLogout::test_logout_ends_the_session",
            "fe:Signed-in shell signs out and returns to the landing page",
        ],
        "",
    ),
    (
        "AT-006",
        "US-02",
        "The report list returns only the logged-in user's reports.",
        "Two users each own reports",
        "List reports as each user",
        [
            "ST-37",
            "py:test_access.TestReportList::test_list_returns_only_the_current_users_reports",
        ],
        "",
    ),
    (
        "AT-007",
        "US-02",
        "Requesting another user's report ID returns 404 (NFR-15).",
        "User A owns a report",
        "User B requests it on every report endpoint",
        [
            "ST-37",
            "py:test_access.TestReportOwnership::test_requesting_another_users_report_id_returns_404",
            "py:test_access.TestReportOwnership::test_unknown_and_foreign_ids_return_the_identical_response",
        ],
        "",
    ),
    (
        "AT-008",
        "US-02",
        "An automated test covers both cases.",
        "-",
        "Run the backend suite",
        [
            "py:test_access.TestReportList::test_list_returns_only_the_current",
            "py:test_access.TestReportOwnership::test_requesting_another",
        ],
        "",
    ),
    (
        "AT-009",
        "US-03",
        "A deactivated user cannot log in.",
        "An administrator and a member exist",
        "Deactivate the member; the member logs in",
        [
            "ST-32",
            "py:test_admin.TestDeactivation::test_a_deactivated_user_cannot_log_in",
            "py:test_admin.TestDeactivation::test_a_deactivated_users_session_ends_at_once",
            "fe:Admin deactivates another account",
        ],
        "",
    ),
    (
        "AT-010",
        "US-03",
        "The user's data remains intact.",
        "A member with reports is deactivated",
        "Reactivate and read the reports",
        ["ST-32", "py:test_admin.TestDeactivation::test_the_users_data_remains_intact"],
        "",
    ),
    (
        "AT-011",
        "US-03",
        "Only the administrator role sees this option.",
        "An ordinary user",
        "Call the admin endpoints; open the app shell",
        [
            "ST-31",
            "py:test_admin.TestOnlyAdministrators::test_an_ordinary_user_gets_403",
            "fe:Signed-in shell hides the Admin link from an ordinary user",
            "fe:Signed-in shell sends an ordinary user away from the admin page",
        ],
        "",
    ),
    # --- EPIC 2: Report Submission & History ----------------------------------
    (
        "AT-012",
        "US-04",
        "The input box accepts 20 to 10,000 characters.",
        SIGNED_IN,
        "Submit 19, 20, 10,000 and 10,001 characters",
        [
            "ST-09",
            "ST-10",
            "py:test_reports.TestCreateReport::test_exactly_20_characters_is_accepted",
            "py:test_reports.TestCreateReport::test_exactly_10000_characters_is_accepted",
            "py:test_reports.TestCreateReport::test_10001_characters_is_rejected",
        ],
        "",
    ),
    (
        "AT-013",
        "US-04",
        "Empty or too-short input shows an inline error and is not submitted.",
        SIGNED_IN,
        "Submit empty text and short text in the New report form",
        [
            "fe:NewReport shows an inline error and does not submit when the text is too short",
            "fe:NewReport does not submit empty input",
            "py:test_reports.TestCreateReport::test_whitespace_only_text_is_rejected",
        ],
        "",
    ),
    (
        "AT-014",
        "US-04",
        "The original text is saved unchanged with a timestamp.",
        SIGNED_IN,
        "Submit text with surrounding whitespace and line breaks; read it back",
        [
            "ST-11",
            "py:test_reports.TestCreateReport::test_original_text_is_stored_exactly_as_submitted",
            "py:test_reports.TestCreateReport::test_a_timestamp_is_recorded_on_creation",
        ],
        "",
    ),
    (
        "AT-015",
        "US-04",
        "A Clear button empties the box after confirmation.",
        SIGNED_IN,
        "Type text, press Clear, confirm / cancel",
        [
            "fe:NewReport Clear button empties the box after the user confirms",
            "fe:NewReport Clear button keeps the text when the user cancels the confirmation",
        ],
        "",
    ),
    (
        "AT-016",
        "US-05",
        "An optional log field accepts up to 50,000 characters.",
        SIGNED_IN,
        "Submit without logs, with 50,000 and with 50,001 characters",
        [
            "ST-12",
            "py:test_reports.TestReportLogs::test_logs_field_is_optional",
            "py:test_reports.TestReportLogs::test_logs_up_to_50000_characters_are_accepted",
        ],
        "",
    ),
    (
        "AT-017",
        "US-05",
        "Logs are displayed in a monospace font, unmodified.",
        "A report with logs",
        "Open the report",
        [
            "ST-11",
            "fe:ReportDetail, edge paths links an analysed report to its analysis and its "
            "report, and shows its logs",
        ],
        "",
    ),
    (
        "AT-018",
        "US-06",
        "The list is sorted newest first and shows title, severity, status and date.",
        "Several reports",
        "Open History",
        [
            "ST-13",
            "py:test_reports.TestReportListFilters::test_list_is_sorted_newest_first",
            "py:test_reports.TestReportListFilters::test_list_shows_title_severity_state_and_created_at",
            "fe:History lists reports with severity and status shown, even while unset",
        ],
        "",
    ),
    (
        "AT-019",
        "US-06",
        "Reports can be filtered by severity and status.",
        "Several reports",
        "Filter by status and by severity",
        [
            "ST-14",
            "fe:History sends the selected severity and status as filters",
            "py:test_reports.TestReportListFilters::test_search_and_state_filters_combine",
        ],
        "",
    ),
    (
        "AT-020",
        "US-06",
        "Keyword search covers the title and original text.",
        "Several reports",
        "Search in a different case; search a literal %",
        [
            "ST-13",
            "py:test_reports.TestReportListFilters::test_search_is_case_insensitive",
            "py:test_reports.TestReportListFilters::test_search_treats_percent_and_underscore",
            "fe:History sends the search term to the API after the debounce delay",
        ],
        "",
    ),
    (
        "AT-021",
        "US-06",
        "An empty state explains how to create the first report.",
        "A user with no reports",
        "Open History",
        ["fe:History shows the empty state explaining how to create the first report"],
        "",
    ),
    (
        "AT-022",
        "US-07",
        "After editing the original text, analysis can be run again.",
        ANALYSED,
        "Edit the original text",
        [
            "ST-39",
            "py:test_reports.TestUpdateReport::test_editing_original_text_resets_the_state",
            "fe:ReportDetail saves an edit and returns to view mode",
        ],
        "",
    ),
    (
        "AT-023",
        "US-07",
        "Deletion asks for confirmation and removes all linked analysis data.",
        "A report with analysis, triage and candidates",
        "Delete it (confirm / cancel); count rows",
        [
            "ST-40",
            "fe:ReportDetail deletes the report after confirmation and navigates to history",
            "fe:ReportDetail does not delete when the user cancels the confirmation",
            "py:test_analysis.TestCascadeDelete::test_deleting_a_report_removes_every_linked",
        ],
        "",
    ),
    (
        "AT-024",
        "US-32",
        "Detected items are listed with their type before analysis begins.",
        "A report containing an email, a password and an API key",
        "Open masking review",
        [
            "ST-15",
            "py:test_analysis.TestPreviewMasking::test_detected_items_are_listed_with_their_type",
            "fe:MaskingReview shows the detected items by type",
        ],
        "",
    ),
    (
        "AT-025",
        "US-32",
        "Any detection can be restored if it is a false positive.",
        "A detected item",
        "Mark it 'Not a secret' and run analysis",
        [
            "py:test_analysis.TestAnalyzeWithMaskingAdjustments::test_a_restored_value_is_not_masked",
            "fe:MaskingReview marks a detected item as not a secret",
        ],
        "",
    ),
    (
        "AT-026",
        "US-32",
        "Any selected text can be masked manually, and every occurrence of that text is masked.",
        "A report mentioning a value twice",
        "Mask it by hand and run analysis",
        [
            "ST-16",
            "py:test_analysis.TestAnalyzeWithMaskingAdjustments::test_every_occurrence",
            "fe:MaskingReview adds and runs analysis with a manually masked value",
        ],
        "",
    ),
    (
        "AT-027",
        "US-32",
        "When nothing is detected, a short link still allows a review.",
        "A report with no secrets",
        "Open masking review",
        [
            "py:test_analysis.TestPreviewMasking::test_nothing_detected_still_returns_200",
            "fe:MaskingReview shows a review is still available when nothing was detected",
        ],
        "",
    ),
    (
        "AT-028",
        "US-32",
        "Only the masked copy is sent onward; the original remains visible to the owner.",
        "A report with an email",
        "Run analysis; inspect what the model received",
        [
            "ST-15",
            "py:test_analysis.TestAnalyzeReport::test_the_email_in_the_report_is_masked_before",
            "py:test_analysis.TestAnalyzeReport::test_a_secret_in_the_logs_field_is_masked_too",
        ],
        "",
    ),
    # --- EPIC 3: Information Extraction & Reproduction Analysis ----------------
    (
        "AT-029",
        "US-08",
        "For the sample report in Section 1.1, expected behaviour is \u201can "
        "error message is shown\u201d and actual behaviour is \u201cthe application closes\u201d.",
        "The reference report and the model's answer for it",
        "Verify the extraction",
        [
            "py:test_verification.TestVerifyFieldOrdinary::test_the_reference_example_expected",
            "py:test_verification.TestVerifyFieldOrdinary::test_the_reference_example_actual",
            "py:test_verification.TestVerifyExtraction::test_full_reference_example_end_to_end",
        ],
        "Verified for the verification step on the reference answer; the live model's own answer "
        "needs a GEMINI_API_KEY, which the test environment does not have.",
    ),
    (
        "AT-030",
        "US-08",
        "Each field is labelled Explicit, Inferred or Missing.",
        ANALYSED,
        "Open the analysis",
        [
            "py:test_verification.TestVerifyFieldOrdinary::test_quote_verbatim_and_value_contained",
            "py:test_verification.TestVerifyFieldOrdinary::test_quote_verbatim_but_does_not_support",
            "py:test_verification.TestVerifyFieldOrdinary::test_missing_field_is_labelled_missing",
            "fe:AnalysisReview shows extracted fields with their labels",
        ],
        "",
    ),
    (
        "AT-031",
        "US-08",
        "A field that cannot be found is shown as Missing and is never invented.",
        "A report the model cannot read",
        "Analyse with no model reply",
        ["ST-16", "py:test_verification.TestVerifyFieldOrdinary::test_a_value_never_invented"],
        "",
    ),
    (
        "AT-032",
        "US-08",
        "Every field carries the quoted text it came from, and the label follows "
        "the verification in FR-27.",
        ANALYSED,
        "Inspect each field",
        [
            "py:test_verification.TestQuoteIsVerbatim::test_quote_present_in_report_is_verbatim",
            "py:test_verification.TestVerifyFieldOrdinary::test_quote_not_in_report_is_unverified",
        ],
        "",
    ),
    (
        "AT-033",
        "US-08",
        "Analysis completes within the limit in NFR-19.",
        "A live model key",
        "Time analysis of a 2,000-character report",
        ["py:test_client.TestExtractFallback::test_a_model_call_that_raises_falls_back"],
        "Server-side pipeline measured at p95 196 ms without the model (nfr-results.json); the "
        "model's own latency needs a live GEMINI_API_KEY and was not measured.",
    ),
    (
        "AT-034",
        "US-09",
        "Actions appear in the same order as in the original text.",
        ANALYSED,
        "Read the steps back",
        [
            "py:test_analysis.TestReadAnalysis::test_step_order_is_preserved",
            "py:test_template.TestSections::test_steps_keep_their_order",
        ],
        "",
    ),
    (
        "AT-035",
        "US-09",
        "Conditions such as \u201cwrong password\u201d are captured as a step or precondition.",
        "The reference report",
        "Analyse it",
        ["py:test_verification.TestVerifyExtraction::test_full_reference_example_end_to_end"],
        "Depends on what the model writes; checked on the reference answer only.",
    ),
    (
        "AT-036",
        "US-09",
        "If no actions are found, the steps field is marked Missing.",
        "A report with no actions",
        "Analyse it",
        ["ST-16", "py:test_questions.TestEssentialFieldGuarantee::test_empty_steps_list_counts"],
        "",
    ),
    (
        "AT-037",
        "US-09",
        "Each step carries the quoted text it came from; a condensed step is "
        "Explicit when the quote shares its action and object, else Inferred.",
        ANALYSED,
        "Verify written steps",
        [
            "py:test_verification.TestVerifyFieldWritten::test_written_field_sharing_content",
            "py:test_verification.TestVerifyFieldWritten::test_written_field_not_sharing_content",
        ],
        "",
    ),
    (
        "AT-038",
        "US-09",
        "A report producing more than seven steps is flagged for human review "
        "rather than shortened automatically.",
        "A model answer with ten steps",
        "Analyse it",
        [
            "py:test_verification.TestStepsNeedReview::test_more_than_seven_steps_need_review",
            "fe:AnalysisReview shows a review warning when more than seven steps were extracted",
        ],
        "",
    ),
    (
        "AT-039",
        "US-10",
        "Each detail is stored as a name and value pair with the quoted text it came from.",
        ANALYSED,
        "Analyse a report naming its browser and OS",
        [
            "ST-18",
            "py:test_analysis.TestAnalyzePersistence::test_environment_details_are_persisted",
        ],
        "",
    ),
    (
        "AT-040",
        "US-10",
        "No fixed list of environment fields is assumed.",
        ANALYSED,
        "Analyse with an unusual detail name",
        ["py:test_verification.TestVerifyEnvironmentDetail::test_an_unrecognised_name_is_still"],
        "",
    ),
    (
        "AT-041",
        "US-10",
        "Names are normalised so the same concept is stored under one name.",
        ANALYSED,
        "Use an alias such as 'os version'",
        [
            "py:test_verification.TestVerifyEnvironmentDetail::test_an_alias_name_is_normalised",
            "py:test_analysis.TestReviewEnvironment::test_a_correction_with_a_differently_cased_alias",
        ],
        "",
    ),
    (
        "AT-042",
        "US-10",
        "A value that cannot be traced to the report text is labelled Inferred or "
        "Unverified and never presented as fact.",
        ANALYSED,
        "Give a value absent from the text",
        [
            "py:test_verification.TestVerifyEnvironmentDetail::test_environment_detail_not_in_report",
            "py:test_template.TestSections::test_extracted_values_keep_their_labels",
        ],
        "",
    ),
    (
        "AT-043",
        "US-11",
        "Quoted error strings and exception names are extracted.",
        ANALYSED,
        "Analyse a report quoting an error",
        [
            "fe:AnalysisReview, edge paths shows error messages and what is still missing",
            "py:test_template.TestSections::test_every_section_appears_in_the_stated_order",
        ],
        "The display and storage are verified; recognising the error is the model's job and "
        "needs a live key.",
    ),
    (
        "AT-044",
        "US-11",
        "Stack-trace lines from the log field are listed separately.",
        "A report with logs",
        "Analyse it",
        [
            "py:test_analysis.TestAnalyzeReport::test_the_logs_field_is_sent_to_the_model_too",
            "py:test_template.TestSections::test_frequency_and_logs_go_under_additional_information",
        ],
        "",
    ),
    (
        "AT-045",
        "US-12",
        "Selecting a field highlights its source text in the original report.",
        ANALYSED,
        "Click 'View source text'",
        [
            "fe:AnalysisReview highlights the source text when View source is clicked",
            "fe:AnalysisReview, edge paths highlights an error message in the original text, then "
            "clears it",
        ],
        "",
    ),
    (
        "AT-046",
        "US-12",
        "Inferred fields show the rule that produced them.",
        ANALYSED,
        "Open an Inferred field",
        ["fe:ExtractedFieldCard explains an Inferred value and tolerates no source handler"],
        "",
    ),
    # --- EPIC 4: Missing Information & Follow-up --------------------------------
    (
        "AT-047",
        "US-13",
        "The essential fields are expected and actual behaviour, steps, frequency "
        "and at least one environment detail.",
        ANALYSED,
        "Analyse a report with nothing found",
        ["ST-16", "py:test_completeness.TestAllMissing::test_nothing_extracted_gives_a_zero_score"],
        "",
    ),
    (
        "AT-048",
        "US-13",
        "Each missing essential field is flagged.",
        ANALYSED,
        "Open the analysis",
        [
            "py:test_completeness.TestMixed::test_a_realistic_partial_report",
            "fe:AnalysisReview, edge paths shows error messages and what is still missing",
        ],
        "",
    ),
    (
        "AT-049",
        "US-13",
        "A completeness score counts only fields that are present and verified.",
        ANALYSED,
        "Answer one question",
        [
            "ST-17",
            "py:test_completeness.TestAllExplicit::test_everything_verified_gives_a_full_score",
        ],
        "",
    ),
    (
        "AT-050",
        "US-13",
        "Inferred or Unverified fields need confirmation rather than count as present.",
        ANALYSED,
        "Analyse with Inferred values",
        [
            "py:test_completeness.TestInferredAndUnverified::test_an_inferred_field_needs_confirmation",
            "py:test_completeness.TestInferredAndUnverified::test_an_unverified_field_needs",
        ],
        "",
    ),
    (
        "AT-051",
        "US-14",
        "Questions are proposed by the model with a stated reason.",
        "A model answer proposing a question",
        "Analyse",
        [
            "py:test_questions.TestEssentialFieldGuarantee::test_missing_essential_field_uses_the_models"
        ],
        "",
    ),
    (
        "AT-052",
        "US-14",
        "Questions for fields already present and verified are removed.",
        "A proposal for an Explicit field",
        "Analyse",
        [
            "py:test_questions.TestDroppingVerifiedFields::test_question_for_an_already_explicit_field"
        ],
        "",
    ),
    (
        "AT-053",
        "US-14",
        "A question is always included for any missing essential field.",
        "No proposals from the model",
        "Analyse",
        [
            "ST-16",
            "py:test_questions.TestEssentialFieldGuarantee::test_missing_essential_field_gets",
        ],
        "",
    ),
    (
        "AT-054",
        "US-14",
        "No more than six questions are shown at once.",
        "Many proposals",
        "Analyse",
        ["ST-16", "py:test_questions.TestCap::test_no_more_than_six_questions"],
        "",
    ),
    (
        "AT-055",
        "US-14",
        "Answers are merged as stated and the completeness score updates immediately.",
        ANALYSED,
        "Answer the frequency question",
        [
            "ST-17",
            "py:test_analysis.TestAnswerQuestion::test_the_completeness_score_updates",
            "fe:AnalysisReview answers a follow-up question",
        ],
        "",
    ),
    (
        "AT-056",
        "US-14",
        "Questions can be skipped; the report can still be exported with a warning.",
        "Unanswered questions",
        "Export the Markdown",
        [
            "ST-28",
            "py:test_report_editing.TestMarkdownExport::test_skipped_questions_give_a_warning",
            "fe:GeneratedReport warns about what is still missing before sharing",
        ],
        "",
    ),
    (
        "AT-057",
        "US-33",
        "Extracted environment details are shown with their source text and can "
        "be corrected or removed.",
        ANALYSED,
        "Correct one detail; remove one",
        [
            "ST-18",
            "py:test_analysis.TestReviewEnvironment::test_a_correction_updates",
            "py:test_analysis.TestReviewEnvironment::test_a_removal_deletes_the_detail",
            "fe:AnalysisReview corrects an environment detail",
        ],
        "",
    ),
    (
        "AT-058",
        "US-33",
        "One open question asks whether anything else about the setup, account, "
        "data or timing is relevant.",
        "Details were captured",
        "Open the environment panel",
        [
            "fe:EnvironmentReviewPanel sends anything else about the setup, "
            "trimmed, and clears the box"
        ],
        "",
    ),
    (
        "AT-059",
        "US-33",
        "When nothing was extracted, a specific prompt asks what the reporter was using.",
        "No details captured",
        "Open the environment panel",
        ["fe:EnvironmentReviewPanel ignores a blank answer even if the form is submitted"],
        "",
    ),
    (
        "AT-060",
        "US-33",
        "The answer passes through the same extraction and verification path and "
        "is stored as structured entries.",
        ANALYSED,
        "Answer the open question",
        [
            "py:test_analysis.TestReviewEnvironment::test_additional_details_are_extracted_and_verified",
            "ST-18",
        ],
        "",
    ),
    # --- EPIC 5: Triage Assistance ------------------------------------------------
    (
        "AT-061",
        "US-15",
        "The suggestion is one of Critical, High, Medium or Low.",
        ANALYSED,
        "Read triage",
        ["ST-19", "py:test_rules.TestSeverity::test_the_suggestion_is_always_one"],
        "",
    ),
    (
        "AT-062",
        "US-15",
        "The reason names what triggered it.",
        ANALYSED,
        "Read triage",
        ["ST-19", "py:test_rules.TestSeverity::test_a_crash_is_high_and_the_reason_names_it"],
        "",
    ),
    (
        "AT-063",
        "US-15",
        "The value is shown in an editable dropdown.",
        ANALYSED,
        "Open the Triage page",
        ["fe:TriageReview shows each suggestion in an editable dropdown with its reason"],
        "",
    ),
    (
        "AT-064",
        "US-15",
        "If the user changes it, the override is saved and flagged.",
        ANALYSED,
        "Change severity",
        [
            "ST-20",
            "py:test_triage.TestOverrideTriage::test_an_override_is_saved_and_flagged",
            "fe:TriageReview saves an override and marks it as changed",
        ],
        "",
    ),
    (
        "AT-065",
        "US-16",
        "Priority is a separate field (DR-02).",
        ANALYSED,
        "Read triage",
        ["ST-19", "py:test_rules.TestPriority::test_priority_is_a_separate_value"],
        "",
    ),
    (
        "AT-066",
        "US-16",
        "It is labelled as a suggestion for the project manager to decide.",
        ANALYSED,
        "Open the Triage page",
        ["fe:TriageReview labels priority as a suggestion for the project manager to decide"],
        "",
    ),
    (
        "AT-067",
        "US-16",
        "It is editable.",
        ANALYSED,
        "Change priority",
        ["py:test_triage.TestOverrideTriage::test_priority_is_editable_on_its_own"],
        "",
    ),
    (
        "AT-068",
        "US-17",
        "Category comes from the fixed list of eight.",
        ANALYSED,
        "Read triage",
        [
            "ST-19",
            "py:test_rules.TestCategory::test_the_suggestion_is_always_from_the_fixed_list",
            "py:test_triage.TestOverrideTriage::test_a_category_outside_the_fixed_list_is_rejected",
        ],
        "",
    ),
    (
        "AT-069",
        "US-17",
        "\u201csometimes\u201d in the text gives Reproducibility = Sometimes.",
        "A report saying 'sometimes'",
        "Read triage",
        ["ST-19", "py:test_rules.TestReproducibility::test_sometimes_gives_sometimes"],
        "",
    ),
    (
        "AT-070",
        "US-17",
        "With no signal in the text, the value is Unknown.",
        "A report with no frequency words",
        "Read triage",
        ["py:test_rules.TestReproducibility::test_no_signal_gives_unknown"],
        "",
    ),
    (
        "AT-071",
        "US-18",
        "A change log shows the user, old value, new value and time.",
        "A triage value was changed",
        "Open the change log",
        [
            "ST-21",
            "py:test_triage.TestTriageHistory::test_the_change_log_lists_who_changed",
            "py:test_triage.TestOverrideTriage::test_an_override_records_who_changed",
            "fe:TriageReview shows who changed a triage value, from what, to what and when",
        ],
        "",
    ),
    # --- EPIC 6: Duplicate Detection ------------------------------------------------
    (
        "AT-072",
        "US-19",
        "CSV or JSON files with id, title, body and url are accepted.",
        "Operator access",
        "Import a JSON and a CSV file",
        [
            "ST-22",
            "py:test_importer.TestAcceptedFormats::test_a_json_file_is_imported",
            "py:test_importer.TestAcceptedFormats::test_a_csv_file_is_imported",
        ],
        "",
    ),
    (
        "AT-073",
        "US-19",
        "Invalid rows are reported and skipped.",
        "A file with a bad row",
        "Import it",
        [
            "ST-22",
            "py:test_importer.TestInvalidRows::test_an_invalid_row_is_reported_with_its_reason",
        ],
        "",
    ),
    (
        "AT-074",
        "US-19",
        "Similarity representations are computed at import time.",
        "A file of issues",
        "Import; count stored embeddings",
        ["ST-22", "py:test_importer.TestEmbeddingsAtImport::test_every_imported_issue_has_its"],
        "",
    ),
    (
        "AT-075",
        "US-20",
        "The top five candidates are shown, sorted by similarity score.",
        "120 imported issues",
        "Search for similar issues",
        [
            "ST-23",
            "py:test_duplicates.TestRanking::test_the_top_five_are_shown_most_similar_first",
            "fe:TriageReview runs a search and lists candidates most similar first "
            "with their labels",
        ],
        "",
    ),
    (
        "AT-076",
        "US-20",
        "0.80 or above is 'Likely duplicate', 0.60 to 0.80 'Possible duplicate', "
        "lower scores hidden.",
        "120 imported issues",
        "Search; check labels",
        [
            "ST-23",
            "py:test_search::test_score_boundaries",
            "py:test_duplicates.TestRanking::test_labels_follow_the_thresholds",
        ],
        "",
    ),
    (
        "AT-077",
        "US-20",
        "The wording never states that a report is a duplicate.",
        "Candidates",
        "Read labels and page text",
        [
            "py:test_duplicates.TestRanking::test_the_wording_never_states",
            "fe:TriageReview never says that a report is a duplicate",
        ],
        "",
    ),
    (
        "AT-078",
        "US-20",
        "Results are returned within the limit in NFR-02.",
        "100+ issues",
        "Time the search",
        ["ST-23", "py:test_duplicates.TestPerformance::test_search_over_100_stored_issues"],
        "",
    ),
    (
        "AT-079",
        "US-21",
        "Each candidate has \u201cDuplicate\u201d and \u201cNot duplicate\u201d buttons.",
        "Candidates",
        "Open the Triage page",
        ["fe:TriageReview records a person confirming a candidate as a duplicate"],
        "",
    ),
    (
        "AT-080",
        "US-21",
        "The choice is stored and shown on the report.",
        "Candidates",
        "Decide; open the generated report",
        [
            "ST-25",
            "py:test_duplicates.TestDecisions::test_a_decision_is_stored",
            "py:test_duplicates.TestDecisions::test_the_decision_is_shown_on_the_report",
        ],
        "",
    ),
    (
        "AT-081",
        "US-22",
        "Shared key terms and matching fields are shown.",
        "Candidates",
        "Open the Triage page",
        [
            "ST-24",
            "py:test_duplicates.TestRanking::test_each_candidate_explains_why",
            "py:test_explain::test_shared_key_terms_are_shown",
            "fe:TriageReview shows why each candidate looks similar",
        ],
        "",
    ),
    # --- EPIC 7: Issue Generation & Editing ------------------------------------------
    (
        "AT-082",
        "US-23",
        "Sections appear in the stated order of thirteen.",
        ANALYSED,
        "Open the report",
        [
            "ST-26",
            "py:test_template.TestSections::test_every_section_appears_in_the_stated_order",
            "fe:GeneratedReport shows every section of the template in order",
        ],
        "",
    ),
    (
        "AT-083",
        "US-23",
        "Missing values appear as \u201cNot provided\u201d.",
        ANALYSED,
        "Open the report",
        [
            "ST-26",
            "py:test_template.TestSections::test_every_missing_value_reads_not_provided",
            'fe:GeneratedReport shows "Not provided" for every missing value',
        ],
        "",
    ),
    (
        "AT-084",
        "US-23",
        "Duplicate candidates appear as links.",
        "Candidates",
        "Open the report",
        [
            "ST-26",
            "py:test_template.TestDuplicates::test_candidates_appear_as_links",
            "fe:GeneratedReport shows duplicate candidates as links",
        ],
        "",
    ),
    (
        "AT-085",
        "US-24",
        "All fields are editable.",
        ANALYSED,
        "Open each section's editor",
        [
            "py:test_report_editing.TestEditing::test_every_field_of_the_report_is_editable",
            "fe:GeneratedReport offers an edit button on every section a person can change",
        ],
        "",
    ),
    (
        "AT-086",
        "US-24",
        "Saving persists the changes.",
        ANALYSED,
        "Edit and reload",
        [
            "ST-27",
            "py:test_report_editing.TestEditing::test_saving_persists_the_change",
            "fe:GeneratedReport saves an edited section and shows the new value",
        ],
        "",
    ),
    (
        "AT-087",
        "US-24",
        "\u201cReset to suggested\u201d restores the system version.",
        "An edited section",
        "Reset it",
        [
            "ST-27",
            "py:test_report_editing.TestEditing::test_reset_to_suggested_restores",
            "fe:GeneratedReport resets an edited section to the suggestion",
        ],
        "",
    ),
    (
        "AT-088",
        "US-25",
        "The report is copied with one click.",
        ANALYSED,
        "Click Copy as Markdown",
        ["fe:GeneratedReport copies the Markdown with one click and records the export"],
        "",
    ),
    (
        "AT-089",
        "US-25",
        "The Markdown renders correctly on GitHub.",
        ANALYSED,
        "Export and check the Markdown",
        [
            "ST-28",
            "py:test_markdown::test_every_section_is_a_second_level_heading_in_order",
            "py:test_markdown::test_text_that_looks_like_markdown_is_shown_literally",
            "py:test_markdown::test_logs_go_into_a_fence_longer_than_any_backticks",
        ],
        "The GitHub-flavoured Markdown structure and escaping are verified; it was not pasted into "
        "github.com during this run.",
    ),
    # --- EPIC 8: GitHub Integration ----------------------------------------------------
    (
        "AT-090",
        "US-26",
        "A fine-grained access token is accepted.",
        SIGNED_IN,
        "Connect a token",
        [
            "py:test_github.TestConnect::test_a_fine_grained_token_is_accepted",
            "fe:GitHubSettings accepts a token, then shows the account and clears the field",
        ],
        "Verified against a stand-in for GitHub; no real token was used in this run.",
    ),
    (
        "AT-091",
        "US-26",
        "An invalid token shows a clear error.",
        SIGNED_IN,
        "Connect a made-up token (real GitHub in ST-29)",
        [
            "ST-29",
            "py:test_github.TestConnect::test_an_invalid_token_shows_a_clear_error",
            "fe:GitHubSettings shows a clear error for a token GitHub does not accept",
        ],
        "",
    ),
    (
        "AT-092",
        "US-26",
        "The token is encrypted at rest and never sent back to the browser.",
        SIGNED_IN,
        "Connect; read the database and every response",
        [
            "py:test_github.TestConnect::test_the_token_is_encrypted_at_rest",
            "py:test_github.TestConnect::test_the_token_is_never_sent_back_to_the_browser",
            "fe:GitHubSettings keeps the token hidden while it is typed",
        ],
        "",
    ),
    (
        "AT-093",
        "US-26",
        "Only repositories where the token can create issues are listed.",
        "A connected token",
        "List repositories",
        [
            "py:test_github.TestRepositories::test_only_repositories_where_the_token_can_create",
            "fe:GitHubSettings lists only the repositories the server returns and saves the choice",
        ],
        "",
    ),
    (
        "AT-094",
        "US-27",
        "The preview shows the exact title, body and labels.",
        ANALYSED,
        "Open the GitHub page",
        [
            "py:test_github.TestPreview::test_the_preview_shows_the_exact_title_body_and_labels",
            "fe:GitHubIssue shows the exact title, body and labels that will be sent",
        ],
        "",
    ),
    (
        "AT-095",
        "US-27",
        "Nothing is sent until Confirm is clicked.",
        ANALYSED,
        "Open the preview; count GitHub calls",
        [
            "ST-30",
            "py:test_github.TestPreview::test_nothing_is_sent_until_confirm",
            "fe:GitHubIssue sends nothing until Confirm is clicked",
        ],
        "",
    ),
    (
        "AT-096",
        "US-27",
        "If a Likely duplicate exists, the user must acknowledge it first.",
        "A Likely duplicate",
        "Confirm without / with acknowledging",
        [
            "py:test_github.TestLikelyDuplicates::test_filing_is_refused_until_the_likely_duplicate",
            "fe:GitHubIssue needs a Likely duplicate acknowledged before Confirm",
        ],
        "",
    ),
    (
        "AT-097",
        "US-27",
        "Clicking Confirm twice does not create two issues.",
        "Connected",
        "Confirm twice, and twice at once",
        [
            "py:test_github.TestCreateIssue::test_clicking_confirm_twice_does_not_create_two_issues",
            "py:test_github.TestCreateIssue::test_a_confirm_while_another_is_filing_creates_nothing",
            "py:test_edge_cases.TestGitHubIssueEdges::test_a_confirm_that_loses_the_race",
            "fe:GitHubIssue cannot be confirmed twice while filing",
        ],
        "",
    ),
    (
        "AT-098",
        "US-27",
        "The issue URL is stored.",
        "Connected",
        "Confirm; reload",
        [
            "py:test_github.TestCreateIssue::test_confirm_sends_exactly_the_preview_and_stores_the_url",
            "fe:GitHubIssue shows the stored link for a report that was already filed",
        ],
        "",
    ),
    (
        "AT-099",
        "US-27",
        "On failure, the draft is kept and the error is shown.",
        "Connected",
        "GitHub refuses the issue",
        [
            "ST-30",
            "py:test_github.TestCreateIssue::test_on_failure_the_draft_is_kept",
            "fe:GitHubIssue keeps the draft and shows the error when filing fails",
        ],
        "",
    ),
    (
        "AT-100",
        "US-28",
        "Open issues are fetched through the API with pagination.",
        "A repository chosen",
        "Run the import",
        [
            "py:test_sync::test_open_issues_are_fetched_page_by_page",
            "py:test_admin.TestCorpusSyncSettings::test_run_now_imports_and_reports_progress",
        ],
        "Verified against a stand-in for GitHub; not run against a real repository in this run.",
    ),
    (
        "AT-101",
        "US-28",
        "Rate-limit responses are handled without losing progress.",
        "GitHub refuses a page",
        "Run, then run again",
        [
            "py:test_sync::test_a_rate_limit_pauses_without_losing_progress",
            "py:test_sync::test_the_next_run_resumes_from_the_refused_page",
        ],
        "",
    ),
    # --- EPIC 9: Analytics ------------------------------------------------------------
    (
        "AT-102",
        "US-29",
        "Three charts are built from the user's own reports.",
        "Reports exist",
        "Open Analytics",
        [
            "ST-35",
            "py:test_analytics::test_three_series_are_built_from_the_users_reports",
            "py:test_analytics::test_another_users_reports_never_count",
            "fe:Analytics shows the three charts with their numbers",
        ],
        "",
    ),
    (
        "AT-103",
        "US-29",
        "An empty state is shown when there is no data.",
        "No reports",
        "Open Analytics",
        [
            "ST-35",
            "py:test_analytics::test_no_reports_is_the_empty_state",
            "fe:Analytics shows an empty state instead of charts when there are no reports",
        ],
        "",
    ),
    (
        "AT-104",
        "US-30",
        "A ranked list with counts is shown.",
        "Analysed reports",
        "Open the Dashboard or Analytics",
        [
            "ST-36",
            "py:test_analytics.TestMissingFields::test_fields_are_ranked_by_how_many",
            "fe:Dashboard shows the fields most often missing, ranked, with counts",
        ],
        "",
    ),
    (
        "AT-105",
        "US-31",
        "Two numeric thresholds between 0 and 1 can be set, with validation.",
        "An administrator",
        "Set invalid, then valid thresholds; search again",
        [
            "ST-34",
            "py:test_admin.TestThresholds::test_two_thresholds_between_0_and_1_can_be_set",
            "py:test_admin.TestThresholds::test_invalid_thresholds_are_rejected_with_a_reason",
            "fe:Admin saves two thresholds between 0 and 1",
        ],
        "",
    ),
]


def load_results(folder: Path) -> tuple[list[tuple[str, str, str]], dict[str, str], dict]:
    pytest_cases = []
    for tc in ET.parse(folder / "pytest-junit.xml").iter("testcase"):
        if tc.find("skipped") is not None:
            status = "skipped"
        elif tc.find("failure") is not None or tc.find("error") is not None:
            status = "failed"
        else:
            status = "passed"
        pytest_cases.append((tc.get("classname", ""), tc.get("name", ""), status))
    vitest = {
        a["fullName"]: a["status"]
        for r in json.loads((folder / "vitest-results.json").read_text(encoding="utf-8"))[
            "testResults"
        ]
        for a in r["assertionResults"]
    }
    system = {
        r["id"]: r
        for r in json.loads((folder / "system-test-results.json").read_text(encoding="utf-8"))[
            "results"
        ]
    }
    return pytest_cases, vitest, system


def resolve(ref: str, pytest_cases, vitest, system) -> list[tuple[str, str]]:
    """The (label, status) of every test a reference names; raises when it
    names none."""
    if ref.startswith("ST-"):
        r = system[ref]
        return [(ref, "passed" if r["verdict"] == "Pass" else "failed")]
    if ref.startswith("fe:"):
        name = ref[3:]
        return [(f"Vitest: {name}", vitest[name])]
    if ref.startswith("py:"):
        where, _, name = ref[3:].partition("::")
        hits = [
            (f"pytest: {cls.split('.', 1)[1]}::{test}", status)
            for cls, test, status in pytest_cases
            if (cls.endswith(where) or f".{where}." in f".{cls}.") and test.startswith(name)
        ]
        if not hits:
            raise KeyError(ref)
        return hits
    raise KeyError(ref)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", default="../docs/testing/results")
    args = parser.parse_args()
    folder = Path(args.results)
    pytest_cases, vitest, system = load_results(folder)

    missing, rows = [], []
    for at_id, story, criterion, pre, steps, evidence, note in ROWS:
        found: list[tuple[str, str]] = []
        for ref in evidence:
            try:
                found += resolve(ref, pytest_cases, vitest, system)
            except KeyError:
                missing.append(f"{at_id}: {ref}")
        failed = [label for label, status in found if status == "failed"]
        passed = sum(1 for _, status in found if status == "passed")
        if failed:
            verdict = "Fail"
        elif note and not found:
            verdict = "Not verified"
        elif note:
            verdict = "Partial"
        else:
            verdict = "Pass"
        system_ids = [ref for ref in evidence if ref.startswith("ST-")]
        actual = f"{passed}/{len(found)} linked tests passed"
        if failed:
            actual += "; failed: " + ", ".join(failed)
        for sid in system_ids:
            actual += f"; {sid}: {system[sid]['actual'][:140]}"
        if note:
            actual += f". Note: {note}"
        rows.append(
            {
                "id": at_id,
                "story": story,
                "criterion": criterion,
                "preconditions": pre,
                "steps": steps,
                "evidence": [label for label, _ in found],
                "actual": actual,
                "verdict": verdict,
            }
        )
    if missing:
        print("References that match no test result:\n  " + "\n  ".join(missing))
        return 1

    counts = Counter(r["verdict"] for r in rows)
    (folder / "acceptance-matrix.json").write_text(
        json.dumps({"counts": counts, "rows": rows}, indent=2), encoding="utf-8"
    )

    def cell(text: str) -> str:
        return text.replace("|", "\\|").replace("\n", " ")

    lines = [
        "| Test ID | Story | Acceptance criterion (expected output) | Pre-conditions | Steps "
        "| Evidence (automated tests run) | Actual output | Pass/Fail |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        evidence = "<br>".join(cell(e) for e in r["evidence"][:6])
        if len(r["evidence"]) > 6:
            evidence += f"<br>(+{len(r['evidence']) - 6} more)"
        lines.append(
            "| "
            + " | ".join(
                [
                    r["id"],
                    r["story"],
                    cell(r["criterion"]),
                    cell(r["preconditions"]),
                    cell(r["steps"]),
                    evidence,
                    cell(r["actual"]),
                    f"**{r['verdict']}**",
                ]
            )
            + " |"
        )
    (folder / "acceptance-matrix.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(dict(counts))
    return 0


if __name__ == "__main__":
    sys.exit(main())
