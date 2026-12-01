"""The dashboard's numbers (US-29, US-30, FR-25): reports by severity, by
category and by week, and the fields most often missing, from the
signed-in user's own reports only."""

from datetime import UTC, date, datetime, timedelta

from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.analysis.completeness import compute_completeness
from app.analysis.questions import ESSENTIAL_FIELDS
from app.deps import CurrentUser, DbSession
from app.models.core import BugReport
from app.models.triage import TriageValue
from app.report.store import read_extraction
from app.schemas.analytics import (
    AnalyticsRead,
    Count,
    MissingFieldCount,
    MissingFieldsRead,
    PeriodCount,
)
from app.triage.rules import CATEGORIES, SEVERITIES

router = APIRouter(tags=["analytics"])

# How each essential field is named to a person, matching the frontend's
# FIELD_LABELS.
MISSING_FIELD_NAMES = {
    "expected_behaviour": "Expected behaviour",
    "actual_behaviour": "Actual behaviour",
    "frequency": "Frequency",
    "steps": "Reproduction steps",
    "environment": "Environment",
}

NOT_TRIAGED = "Not triaged"
# The timeline covers at most this many weeks, ending this week.
MAX_WEEKS = 26


def _week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


@router.get("/analytics", response_model=AnalyticsRead)
def read_analytics(current_user: CurrentUser, db: DbSession) -> AnalyticsRead:
    """Counts for the three dashboard charts (US-29 criterion 1). Every
    query filters by the current user, so another user's reports never
    count (NFR-15). A report not yet triaged counts as "Not triaged" rather
    than being guessed into a value. Weeks with no reports are listed with
    a zero, so the timeline has no gaps."""
    reports = db.execute(select(BugReport).where(BugReport.user_id == current_user.id)).scalars()
    reports = list(reports)
    categories = dict(
        db.execute(
            select(TriageValue.report_id, TriageValue.value)
            .join(BugReport, TriageValue.report_id == BugReport.id)
            .where(BugReport.user_id == current_user.id, TriageValue.field_name == "category")
        ).all()
    )

    severity_counts = dict.fromkeys((*SEVERITIES, NOT_TRIAGED), 0)
    category_counts = dict.fromkeys((*CATEGORIES, NOT_TRIAGED), 0)
    week_counts: dict[date, int] = {}
    for report in reports:
        severity_counts[report.severity or NOT_TRIAGED] += 1
        category_counts[categories.get(report.id, NOT_TRIAGED)] += 1
        created = report.created_at
        if created.tzinfo is None:
            created = created.replace(tzinfo=UTC)
        week = _week_start(created.date())
        week_counts[week] = week_counts.get(week, 0) + 1

    by_week: list[PeriodCount] = []
    if week_counts:
        this_week = _week_start(datetime.now(UTC).date())
        first = max(min(week_counts), this_week - timedelta(weeks=MAX_WEEKS - 1))
        week = first
        while week <= this_week:
            by_week.append(PeriodCount(week_start=week, count=week_counts.get(week, 0)))
            week += timedelta(weeks=1)

    return AnalyticsRead(
        total_reports=len(reports),
        by_severity=[Count(name=k, count=v) for k, v in severity_counts.items()],
        by_category=[Count(name=k, count=v) for k, v in category_counts.items()],
        by_week=by_week,
    )


@router.get("/analytics/missing-fields", response_model=MissingFieldsRead)
def read_missing_fields(current_user: CurrentUser, db: DbSession) -> MissingFieldsRead:
    """The essential fields the user's analysed reports most often leave
    out, most often first, with how many reports miss each (US-30 criterion
    1). "Missing" is the same rule the completeness score uses (US-13), so
    the two never disagree. Only analysed reports count: a Draft has not
    been read yet, so nothing about it is known to be missing. Only the
    user's own reports count (NFR-15)."""
    # Each report's fields are loaded with all the others in two queries,
    # rather than two queries per report: against a database across the
    # network, that is the difference between a fixed cost and one that
    # grows with every report the user files.
    reports = db.execute(
        select(BugReport)
        .where(BugReport.user_id == current_user.id, BugReport.state != "Draft")
        .options(
            selectinload(BugReport.extracted_fields),
            selectinload(BugReport.environment_details),
        )
    ).scalars()
    counts = dict.fromkeys(ESSENTIAL_FIELDS, 0)
    analysed = 0
    for report in reports:
        analysed += 1
        for field in compute_completeness(read_extraction(report)).missing_fields:
            counts[field] += 1
    # sorted() is stable, so equal counts keep the essential fields' order.
    ranked = sorted(counts.items(), key=lambda item: item[1], reverse=True)
    return MissingFieldsRead(
        analysed_reports=analysed,
        fields=[
            MissingFieldCount(field=field, name=MISSING_FIELD_NAMES[field], count=count)
            for field, count in ranked
        ],
    )
