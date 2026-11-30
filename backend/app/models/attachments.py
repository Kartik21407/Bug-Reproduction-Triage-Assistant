"""SQLAlchemy model for the files attached to a report: screenshots and PDF
documents a reporter adds beside the text.

The file itself is stored in the database, in `data`, rather than on the
server's disk. A hosted server's disk is wiped on every deploy, while the
database is the one thing that persists; it also means a report's files are
deleted with it by the same ON DELETE CASCADE as everything else, and are
covered by the same per-user ownership check (NFR-15).
"""

import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, LargeBinary, String, func
from sqlalchemy.orm import Mapped, deferred, mapped_column, relationship

from app.db import Base

if TYPE_CHECKING:
    from app.models.core import BugReport


class ReportAttachment(Base):
    __tablename__ = "report_attachments"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("bug_reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # The name as the reporter's computer gave it, cleaned of any folder part.
    # Shown to people only; never used as a path.
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    # Decided from the file's own first bytes, never from what the browser
    # claimed, so a file is only ever served back as the type it really is.
    content_type: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    # Deferred: listing a report's files never loads their contents.
    data: Mapped[bytes] = deferred(mapped_column(LargeBinary, nullable=False))
    # Set in Python, to the microsecond, so two files added in the same
    # second (or the same transaction, where now() is one fixed value) still
    # read back in the order they were added.
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
        nullable=False,
    )

    report: Mapped["BugReport"] = relationship(back_populates="attachments")
