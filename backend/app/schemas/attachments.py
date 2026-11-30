"""Response model for a report's attached files (app/api/attachments.py).
The file contents are never part of this body; they are fetched from the
attachment's own URL."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class AttachmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    filename: str
    content_type: str
    size_bytes: int
    created_at: datetime
