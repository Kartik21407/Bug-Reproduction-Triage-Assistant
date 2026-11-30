"""Routes for the screenshots and PDFs attached to a user's own report:
upload, list, download and delete.

Every route goes through `get_owned_report_or_404`, so another user's
report, and every file on it, is a 404 exactly as it is elsewhere (NFR-15).

A file's type is decided from its first bytes, never from its name or the
type the browser sent. Only PNG, JPEG, GIF, WebP and PDF are accepted, and a
file is served back only as the type it was found to be, with
`X-Content-Type-Options: nosniff`, so an upload can never be made to run as
a web page on this site.
"""

import os
import unicodedata
from typing import Annotated
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, File, HTTPException, Response, UploadFile, status
from sqlalchemy import func, select

from app.api.reports import get_owned_report_or_404
from app.deps import CurrentUser, DbSession
from app.models.attachments import ReportAttachment
from app.schemas.attachments import AttachmentRead

router = APIRouter(prefix="/reports", tags=["attachments"])

# 4 MB per file keeps a whole upload, form encoding included, under the
# 4.5 MB request limit of the hosting proxy in front of the API.
MAX_ATTACHMENT_BYTES = 4 * 1024 * 1024
MAX_ATTACHMENTS_PER_REPORT = 5
MAX_FILENAME_LENGTH = 255


def detect_content_type(data: bytes) -> str | None:
    """The media type the file's own first bytes declare, or None for any
    type that is not accepted."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    return None


def clean_filename(name: str | None) -> str:
    """The last part of the name the browser sent, without control
    characters, at most 255 characters. Some browsers send a whole Windows
    path, so both kinds of slash are treated as folder separators."""
    base = os.path.basename((name or "").replace("\\", "/"))
    base = "".join(ch for ch in base if unicodedata.category(ch)[0] != "C").strip()
    return base[-MAX_FILENAME_LENGTH:] or "attachment"


def _get_owned_attachment_or_404(
    db: DbSession, current_user: CurrentUser, report_id: UUID, attachment_id: UUID
) -> ReportAttachment:
    get_owned_report_or_404(db, current_user, report_id)
    attachment = db.execute(
        select(ReportAttachment).where(
            ReportAttachment.id == attachment_id, ReportAttachment.report_id == report_id
        )
    ).scalar_one_or_none()
    if attachment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attachment not found")
    return attachment


@router.post(
    "/{report_id}/attachments",
    response_model=AttachmentRead,
    status_code=status.HTTP_201_CREATED,
)
def upload_attachment(
    report_id: UUID,
    file: Annotated[UploadFile, File()],
    current_user: CurrentUser,
    db: DbSession,
) -> ReportAttachment:
    """Stores one image or PDF on the report. 413 above 4 MB, 415 for any
    other type, 409 once the report has five files."""
    report = get_owned_report_or_404(db, current_user, report_id)

    count = db.execute(
        select(func.count()).where(ReportAttachment.report_id == report.id)
    ).scalar_one()
    if count >= MAX_ATTACHMENTS_PER_REPORT:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A report can have at most {MAX_ATTACHMENTS_PER_REPORT} attachments.",
        )

    # One byte more than the limit is enough to know the file is too large,
    # without reading the rest of it into memory.
    data = file.file.read(MAX_ATTACHMENT_BYTES + 1)
    if not data:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="The file is empty."
        )
    if len(data) > MAX_ATTACHMENT_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Each file can be at most 4 MB.",
        )
    content_type = detect_content_type(data)
    if content_type is None:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Only PNG, JPEG, GIF and WebP images and PDF files can be attached.",
        )

    attachment = ReportAttachment(
        report_id=report.id,
        filename=clean_filename(file.filename),
        content_type=content_type,
        size_bytes=len(data),
        data=data,
    )
    db.add(attachment)
    db.commit()
    db.refresh(attachment)
    return attachment


@router.get("/{report_id}/attachments", response_model=list[AttachmentRead])
def list_attachments(
    report_id: UUID, current_user: CurrentUser, db: DbSession
) -> list[ReportAttachment]:
    """The report's files, oldest first, without their contents."""
    return get_owned_report_or_404(db, current_user, report_id).attachments


@router.get("/{report_id}/attachments/{attachment_id}")
def download_attachment(
    report_id: UUID, attachment_id: UUID, current_user: CurrentUser, db: DbSession
) -> Response:
    """The file itself, exactly as uploaded, shown in the browser rather
    than saved, so a screenshot opens as an image and a PDF in the viewer."""
    attachment = _get_owned_attachment_or_404(db, current_user, report_id, attachment_id)
    return Response(
        content=attachment.data,
        media_type=attachment.content_type,
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{quote(attachment.filename)}",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=3600",
        },
    )


@router.delete("/{report_id}/attachments/{attachment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_attachment(
    report_id: UUID, attachment_id: UUID, current_user: CurrentUser, db: DbSession
) -> None:
    attachment = _get_owned_attachment_or_404(db, current_user, report_id, attachment_id)
    db.delete(attachment)
    db.commit()
