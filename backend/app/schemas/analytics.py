"""Response shape for the dashboard (`docs/design.md` section 7.7, US-29)."""

from datetime import date

from pydantic import BaseModel


class Count(BaseModel):
    name: str
    count: int


class PeriodCount(BaseModel):
    # The Monday that starts the week.
    week_start: date
    count: int


class AnalyticsRead(BaseModel):
    """Three series, all from the signed-in user's own reports (US-29
    criterion 1). `total_reports` of zero is the empty state (criterion 2)."""

    total_reports: int
    by_severity: list[Count]
    by_category: list[Count]
    by_week: list[PeriodCount]


class MissingFieldCount(BaseModel):
    """One essential field, its name as shown to a person, and how many of
    the user's analysed reports leave it out."""

    field: str
    name: str
    count: int


class MissingFieldsRead(BaseModel):
    """US-30 criterion 1: every essential field, most often missing first.
    `analysed_reports` of zero means there is nothing to rank yet."""

    analysed_reports: int
    fields: list[MissingFieldCount]
