"""Tests for the report attachment routes (app/api/attachments.py): upload,
list, download and delete of the screenshots and PDFs on a report."""

import pytest
from sqlalchemy import select

from app.api import attachments as attachments_module
from app.api.attachments import clean_filename, detect_content_type
from app.models.attachments import ReportAttachment
from tests.conftest import TestingSessionLocal, create_report, register_and_login

REPORT_TEXT = "The settings page shows a blank screen after I press save."
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
GIF = b"GIF89a" + b"\x00" * 64
WEBP = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"\x00" * 64
PDF = b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n1 0 obj\n<<>>\nendobj\n%%EOF\n"


def _report(client, email: str = "user@example.com") -> str:
    register_and_login(client, email)
    return create_report(client, REPORT_TEXT).json()["id"]


def _upload(client, report_id: str, name: str, data: bytes, claimed: str = "image/png"):
    return client.post(
        f"/api/reports/{report_id}/attachments", files={"file": (name, data, claimed)}
    )


class TestUpload:
    def test_an_image_is_stored_exactly_as_uploaded(self, client):
        report_id = _report(client)

        response = _upload(client, report_id, "blank-screen.png", PNG)

        assert response.status_code == 201
        body = response.json()
        assert body["filename"] == "blank-screen.png"
        assert body["content_type"] == "image/png"
        assert body["size_bytes"] == len(PNG)
        assert "data" not in body
        with TestingSessionLocal() as db:
            stored = db.execute(select(ReportAttachment)).scalar_one()
            assert stored.data == PNG
            assert str(stored.report_id) == report_id

    def test_a_pdf_is_accepted(self, client):
        report_id = _report(client)

        response = _upload(client, report_id, "crash-log.pdf", PDF, "application/pdf")

        assert response.status_code == 201
        assert response.json()["content_type"] == "application/pdf"

    def test_the_type_comes_from_the_file_not_from_what_the_browser_claims(self, client):
        """A PNG sent as text/html is still stored and served as image/png."""
        report_id = _report(client)

        response = _upload(client, report_id, "shot.png", PNG, "text/html")

        assert response.json()["content_type"] == "image/png"

    def test_a_file_that_is_not_an_image_or_pdf_is_415(self, client):
        report_id = _report(client)

        response = _upload(client, report_id, "page.html", b"<script>alert(1)</script>")

        assert response.status_code == 415
        assert "PNG, JPEG, GIF and WebP" in response.json()["detail"]

    def test_a_pdf_name_on_a_file_that_is_not_a_pdf_is_415(self, client):
        report_id = _report(client)

        response = _upload(client, report_id, "notes.pdf", b"just text", "application/pdf")

        assert response.status_code == 415

    def test_an_empty_file_is_422(self, client):
        report_id = _report(client)

        response = _upload(client, report_id, "empty.png", b"")

        assert response.status_code == 422
        assert response.json()["detail"] == "The file is empty."

    def test_a_file_over_the_limit_is_413_and_nothing_is_stored(self, client, monkeypatch):
        monkeypatch.setattr(attachments_module, "MAX_ATTACHMENT_BYTES", 32)
        report_id = _report(client)

        response = _upload(client, report_id, "big.png", PNG)

        assert response.status_code == 413
        assert response.json()["detail"] == "Each file can be at most 4 MB."
        with TestingSessionLocal() as db:
            assert db.execute(select(ReportAttachment)).scalars().all() == []

    def test_a_file_exactly_at_the_limit_is_accepted(self, client, monkeypatch):
        monkeypatch.setattr(attachments_module, "MAX_ATTACHMENT_BYTES", len(PNG))
        report_id = _report(client)

        assert _upload(client, report_id, "exact.png", PNG).status_code == 201

    def test_a_sixth_file_is_409(self, client):
        report_id = _report(client)
        for n in range(5):
            assert _upload(client, report_id, f"shot-{n}.png", PNG).status_code == 201

        response = _upload(client, report_id, "one-too-many.png", PNG)

        assert response.status_code == 409
        assert response.json()["detail"] == "A report can have at most 5 attachments."

    def test_a_request_without_a_file_is_422(self, client):
        report_id = _report(client)

        assert client.post(f"/api/reports/{report_id}/attachments").status_code == 422

    def test_uploading_to_another_users_report_is_404(self, client):
        """NFR-15."""
        report_id = _report(client, "owner@example.com")
        client.post("/api/auth/logout")
        register_and_login(client, "other@example.com")

        assert _upload(client, report_id, "shot.png", PNG).status_code == 404

    def test_uploading_requires_a_session(self, client):
        url = "/api/reports/00000000-0000-0000-0000-000000000000/attachments"

        response = client.post(url, files={"file": ("shot.png", PNG, "image/png")})

        assert response.status_code == 401


class TestListAndDownload:
    def test_files_are_listed_oldest_first_without_their_contents(self, client):
        report_id = _report(client)
        _upload(client, report_id, "first.png", PNG)
        _upload(client, report_id, "second.pdf", PDF, "application/pdf")

        response = client.get(f"/api/reports/{report_id}/attachments")

        assert response.status_code == 200
        assert [a["filename"] for a in response.json()] == ["first.png", "second.pdf"]
        assert all("data" not in a for a in response.json())

    def test_a_report_without_files_lists_none(self, client):
        report_id = _report(client)

        assert client.get(f"/api/reports/{report_id}/attachments").json() == []

    def test_a_download_returns_the_same_bytes_shown_inline(self, client):
        report_id = _report(client)
        attachment_id = _upload(client, report_id, "crash log.pdf", PDF, "application/pdf").json()[
            "id"
        ]

        response = client.get(f"/api/reports/{report_id}/attachments/{attachment_id}")

        assert response.status_code == 200
        assert response.content == PDF
        assert response.headers["content-type"] == "application/pdf"
        assert response.headers["content-disposition"] == "inline; filename*=UTF-8''crash%20log.pdf"
        assert response.headers["x-content-type-options"] == "nosniff"

    def test_another_users_files_are_404(self, client):
        """NFR-15: neither the list nor the file itself."""
        report_id = _report(client, "owner@example.com")
        attachment_id = _upload(client, report_id, "shot.png", PNG).json()["id"]
        client.post("/api/auth/logout")
        register_and_login(client, "other@example.com")

        assert client.get(f"/api/reports/{report_id}/attachments").status_code == 404
        url = f"/api/reports/{report_id}/attachments/{attachment_id}"
        assert client.get(url).status_code == 404
        assert client.delete(url).status_code == 404

    def test_a_file_from_one_report_cannot_be_read_through_another(self, client):
        first = _report(client)
        second = create_report(client, REPORT_TEXT).json()["id"]
        attachment_id = _upload(client, first, "shot.png", PNG).json()["id"]

        response = client.get(f"/api/reports/{second}/attachments/{attachment_id}")

        assert response.status_code == 404
        assert response.json()["detail"] == "Attachment not found"


class TestDelete:
    def test_a_file_can_be_removed(self, client):
        report_id = _report(client)
        attachment_id = _upload(client, report_id, "shot.png", PNG).json()["id"]

        response = client.delete(f"/api/reports/{report_id}/attachments/{attachment_id}")

        assert response.status_code == 204
        assert client.get(f"/api/reports/{report_id}/attachments").json() == []

    def test_deleting_the_report_deletes_its_files(self, client):
        """US-07 criterion 2: everything linked to a report goes with it."""
        report_id = _report(client)
        _upload(client, report_id, "shot.png", PNG)
        _upload(client, report_id, "doc.pdf", PDF, "application/pdf")

        client.delete(f"/api/reports/{report_id}")

        with TestingSessionLocal() as db:
            assert db.execute(select(ReportAttachment)).scalars().all() == []


class TestDetectContentType:
    @pytest.mark.parametrize(
        ("data", "expected"),
        [
            (PNG, "image/png"),
            (JPEG, "image/jpeg"),
            (b"GIF87a" + b"\x00" * 8, "image/gif"),
            (GIF, "image/gif"),
            (WEBP, "image/webp"),
            (PDF, "application/pdf"),
            (b"RIFF\x24\x00\x00\x00WAVEfmt ", None),  # RIFF, but audio
            (b"PK\x03\x04", None),  # a zip, or a .docx
            (b"<svg xmlns='http://www.w3.org/2000/svg'/>", None),
        ],
    )
    def test_each_accepted_type_is_known_by_its_first_bytes(self, data, expected):
        assert detect_content_type(data) == expected


class TestCleanFilename:
    @pytest.mark.parametrize(
        ("sent", "stored"),
        [
            ("screenshot.png", "screenshot.png"),
            ("C:\\Users\\me\\Desktop\\shot.png", "shot.png"),
            ("../../etc/passwd.png", "passwd.png"),
            ("bad\x00na\nme.png", "badname.png"),
            ("", "attachment"),
            (None, "attachment"),
            ("folder/", "attachment"),
        ],
    )
    def test_only_a_plain_name_is_kept(self, sent, stored):
        assert clean_filename(sent) == stored

    def test_a_very_long_name_keeps_its_end_so_the_extension_survives(self):
        name = "x" * 300 + ".png"

        cleaned = clean_filename(name)

        assert len(cleaned) == 255
        assert cleaned.endswith(".png")
