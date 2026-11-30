"""White-box tests for the small shared modules every request passes
through: the per-request database session (app/db.py), the session
cookie check (app/deps.py), hashing and token handling (app/security.py),
the embedding column type (app/models/types.py), and the request
validators in app/schemas/. Each test targets a branch the API-level
suites do not reach on their own."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest
from pydantic import ValidationError
from sqlalchemy import JSON
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models.types import Embedding
from app.schemas.core import ReportUpdate
from app.schemas.report import MAX_ITEM_LENGTH, MAX_ITEMS, ReportEditRequest
from app.security import (
    SecretStoreUnavailableError,
    decode_session_token,
    encrypt_secret,
    hash_password,
    verify_password,
)
from tests.conftest import register_and_login


class TestGetDb:
    def test_one_session_is_yielded_and_closed_afterwards(self, monkeypatch):
        closed: list[bool] = []
        generator = get_db()

        session = next(generator)
        monkeypatch.setattr(session, "close", lambda: closed.append(True))
        generator.close()

        assert isinstance(session, Session)
        assert closed == [True]


class TestSessionCookie:
    def test_a_cookie_that_is_not_a_valid_token_is_401(self, client):
        client.cookies.set(get_settings().session_cookie_name, "not-a-jwt")

        response = client.get("/api/auth/me")

        assert response.status_code == 401
        assert response.json() == {"detail": "Not authenticated"}

    def test_a_valid_token_for_a_user_that_no_longer_exists_is_401(self, client):
        register_and_login(client)
        settings = get_settings()
        token = jwt.encode(
            {"sub": str(uuid4()), "exp": datetime.now(UTC) + timedelta(minutes=5)},
            settings.jwt_secret_key,
            algorithm=settings.jwt_algorithm,
        )
        client.cookies.set(settings.session_cookie_name, token)

        assert client.get("/api/auth/me").status_code == 401


class TestPasswords:
    def test_a_correct_password_verifies(self):
        assert verify_password("hunter2-long", hash_password("hunter2-long")) is True

    def test_a_malformed_stored_hash_is_false_not_an_exception(self):
        """Any argon2 failure other than a mismatch (here: a hash that is not
        an argon2 hash at all) still reads as 'wrong password'."""
        assert verify_password("anything", "not-an-argon2-hash") is False


class TestSessionTokens:
    @pytest.mark.parametrize(
        "payload",
        [
            {},  # no "sub" claim: KeyError
            {"sub": "not-a-uuid"},  # ValueError
        ],
    )
    def test_a_token_without_a_usable_user_id_decodes_to_none(self, payload):
        settings = get_settings()
        token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)

        assert decode_session_token(token) is None

    def test_a_token_signed_with_another_key_decodes_to_none(self):
        token = jwt.encode({"sub": str(uuid4())}, "some-other-secret-key-0123456789")

        assert decode_session_token(token) is None


class TestEncryptionKey:
    def test_a_key_that_is_not_a_fernet_key_switches_secrets_off(self, monkeypatch):
        monkeypatch.setattr(get_settings(), "token_encryption_key", "too-short")

        with pytest.raises(SecretStoreUnavailableError, match="not a valid key"):
            encrypt_secret("ghp_example")


class TestEmbeddingColumn:
    def test_postgresql_stores_a_pgvector_column(self):
        impl = Embedding().load_dialect_impl(postgresql.dialect())

        assert type(impl).__name__ == "VECTOR"

    def test_other_databases_store_json(self):
        impl = Embedding().load_dialect_impl(sqlite.dialect())

        assert isinstance(impl, JSON)

    def test_null_passes_through_both_ways(self):
        column = Embedding()

        assert column.process_bind_param(None, sqlite.dialect()) is None
        assert column.process_result_value(None, sqlite.dialect()) is None

    def test_values_become_plain_floats_both_ways(self):
        column = Embedding()

        assert column.process_bind_param([1, 2], sqlite.dialect()) == [1.0, 2.0]
        assert column.process_result_value((3, 4), sqlite.dialect()) == [3.0, 4.0]


class TestReportUpdateSchema:
    def test_an_explicit_null_original_text_is_accepted_as_no_change(self):
        assert ReportUpdate(original_text=None).original_text is None


class TestReportEditSchema:
    def test_too_many_list_items_are_rejected(self):
        with pytest.raises(ValidationError, match=f"At most {MAX_ITEMS} items"):
            ReportEditRequest(field="steps", items=["step"] * (MAX_ITEMS + 1))

    def test_a_list_item_that_is_too_long_is_rejected(self):
        with pytest.raises(ValidationError, match="Each item is at most"):
            ReportEditRequest(field="steps", items=["x" * (MAX_ITEM_LENGTH + 1)])

    def test_too_many_environment_details_are_rejected(self):
        details = [{"name": f"n{i}", "value": "v"} for i in range(MAX_ITEMS + 1)]

        with pytest.raises(ValidationError, match="environment details"):
            ReportEditRequest(field="environment", environment=details)
