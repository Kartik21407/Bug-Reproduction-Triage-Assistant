"""Request and response shapes for the triage endpoints (`docs/design.md`
section 7.3, US-15, US-16, US-17, US-18)."""

from datetime import datetime

from pydantic import BaseModel, model_validator

from app.triage.rules import OPTIONS, TriageField


class TriageValueRead(BaseModel):
    """One triage field: the value in force, the rule-based suggestion and
    the reason for it, whether a person changed it, and every value it may
    take, so the interface can offer exactly those in its dropdown."""

    value: str
    suggested_value: str
    reason: str
    overridden: bool
    options: list[str]


class TriageRead(BaseModel):
    severity: TriageValueRead
    priority: TriageValueRead
    category: TriageValueRead
    reproducibility: TriageValueRead


class TriageChangeRead(BaseModel):
    """One entry of the change log (US-18 criterion 1): who changed which
    field, from what, to what, and when. `changed_by` is the email of the
    person who made the change."""

    field: TriageField
    old_value: str
    new_value: str
    changed_by: str
    changed_at: datetime


class TriageOverrideRequest(BaseModel):
    """A person setting one triage field (US-15 criterion 4, US-16
    criterion 3). The value must be one of that field's own options."""

    field: TriageField
    value: str

    @model_validator(mode="after")
    def _value_is_an_option(self) -> "TriageOverrideRequest":
        options = OPTIONS[self.field]
        if self.value not in options:
            raise ValueError(f"{self.value} is not a {self.field} value; use one of {options}")
        return self
