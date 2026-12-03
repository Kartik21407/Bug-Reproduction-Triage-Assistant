"""Tests for US-01: register, log in, log out, and that passwords are
stored hashed."""

import pytest
from sqlalchemy import select

from app.models.core import User
from app.password_policy import COMMON_MESSAGE, EMAIL_MESSAGE, PATTERN_MESSAGE
from app.security import hash_password
from tests.conftest import (
    VALID_PASSWORD,
    TestingSessionLocal,
    login_user,
    register_and_login,
    register_user,
)


class TestRegister:
    def test_valid_registration_succeeds(self, client):
        # Arrange
        payload = {"email": "new.user@example.com", "password": VALID_PASSWORD}

        # Act
        response = register_user(client, payload["email"], payload["password"])

        # Assert
        assert response.status_code == 201
        body = response.json()
        assert body["email"] == payload["email"]
        assert "password" not in body
        assert "password_hash" not in body

    def test_password_under_8_characters_is_rejected(self, client):
        """US-01 criterion 1: registration requires a password of at least
        8 characters."""
        # Arrange / Act
        response = register_user(client, "short.pw@example.com", "short1")

        # Assert
        assert response.status_code == 422

    @pytest.mark.parametrize(
        ("email", "password", "message"),
        [
            ("weak@example.com", "12345678", COMMON_MESSAGE),
            ("weak@example.com", "PassWord123", COMMON_MESSAGE),
            ("weak@example.com", "aaaaaaaa", PATTERN_MESSAGE),
            ("weak@example.com", "lmnopqrs", PATTERN_MESSAGE),
            ("weak@example.com", "98765432", PATTERN_MESSAGE),
            ("kartik.shah@example.com", "Kartik.Shah2026", EMAIL_MESSAGE),
        ],
    )
    def test_an_easily_guessed_password_is_rejected_with_a_reason(
        self, client, email, password, message
    ):
        """NIST SP 800-63B: common passwords, repeated or straight runs and
        the person's own email name are refused, saying which, and nothing
        is created."""
        response = register_user(client, email, password)

        assert response.status_code == 422
        assert response.json()["detail"][0]["msg"] == message
        assert login_user(client, email, password).status_code == 401

    @pytest.mark.parametrize(
        ("email", "password"),
        [
            # Not one of the rules: a mix of characters, a broken run, and a
            # name too short to count ("ab") inside an otherwise fine password.
            ("weak@example.com", "blue-river-42-lamp"),
            ("weak@example.com", "13572468"),
            ("ab@example.com", "lab-coat-mornings"),
        ],
    )
    def test_a_password_that_is_hard_to_guess_is_accepted(self, client, email, password):
        assert register_user(client, email, password).status_code == 201

    def test_an_existing_weak_password_can_still_sign_in(self, client):
        """Only registration checks the rules, so an account made before them
        is not locked out."""
        with TestingSessionLocal() as db:
            db.add(User(email="old@example.com", password_hash=hash_password("12345678")))
            db.commit()

        assert login_user(client, "old@example.com", "12345678").status_code == 200

    def test_invalid_email_is_rejected(self, client):
        """US-01 criterion 1: registration requires a valid email."""
        # Arrange / Act
        response = register_user(client, "not-an-email", VALID_PASSWORD)

        # Assert
        assert response.status_code == 422

    def test_duplicate_email_returns_account_already_exists(self, client):
        """US-01 criterion 2: a duplicate email shows "Account already
        exists"."""
        # Arrange
        register_user(client, "taken@example.com")

        # Act
        response = register_user(client, "taken@example.com")

        # Assert
        assert response.status_code == 409
        assert response.json()["detail"] == "Account already exists"

    def test_email_is_stored_lowercase_so_case_cannot_bypass_the_duplicate_check(self, client):
        # Arrange
        register_user(client, "Mixed.Case@Example.com")

        # Act
        response = register_user(client, "mixed.case@example.com")

        # Assert
        assert response.status_code == 409

    def test_password_is_stored_hashed_not_plaintext(self, client):
        """US-01 criterion 4 and NFR-03: passwords are stored only as
        salted hashes."""
        # Arrange / Act
        register_user(client, "hashed@example.com", VALID_PASSWORD)

        # Assert
        with TestingSessionLocal() as db:
            user = db.execute(select(User).where(User.email == "hashed@example.com")).scalar_one()
            assert user.password_hash != VALID_PASSWORD
            assert VALID_PASSWORD not in user.password_hash
            assert user.password_hash.startswith("$argon2")


class TestLogin:
    def test_valid_credentials_return_the_user_and_set_a_session_cookie(self, client):
        # Arrange
        register_user(client, "login@example.com")

        # Act
        response = login_user(client, "login@example.com")

        # Assert
        assert response.status_code == 200
        assert response.json()["email"] == "login@example.com"
        assert "session" in response.cookies

    def test_session_cookie_is_httponly_and_samesite_lax(self, client):
        # Arrange
        register_user(client, "cookieflags@example.com")

        # Act
        response = login_user(client, "cookieflags@example.com")

        # Assert
        set_cookie = response.headers.get("set-cookie", "")
        assert "HttpOnly" in set_cookie
        assert "samesite=lax" in set_cookie.lower()

    def test_wrong_password_returns_generic_error(self, client):
        """US-01 criterion 3: wrong credentials show a generic error that
        does not reveal which field was wrong."""
        # Arrange
        register_user(client, "wrongpw@example.com")

        # Act
        response = login_user(client, "wrongpw@example.com", "not-the-password")

        # Assert
        assert response.status_code == 401
        assert response.json()["detail"] == "Invalid email or password"

    def test_unknown_email_returns_the_same_generic_error(self, client):
        """US-01 criterion 3: the message for an unknown email matches the
        message for a wrong password, so neither is distinguishable."""
        # Arrange / Act
        response = login_user(client, "never-registered@example.com", VALID_PASSWORD)

        # Assert
        assert response.status_code == 401
        assert response.json()["detail"] == "Invalid email or password"


class TestCurrentUser:
    def test_me_without_a_session_returns_401(self, client):
        # Arrange / Act
        response = client.get("/api/auth/me")

        # Assert
        assert response.status_code == 401

    def test_me_with_a_session_returns_the_user(self, client):
        # Arrange
        register_and_login(client, "me@example.com")

        # Act
        response = client.get("/api/auth/me")

        # Assert
        assert response.status_code == 200
        assert response.json()["email"] == "me@example.com"


class TestLogout:
    def test_logout_ends_the_session(self, client):
        """US-01 criterion 5: logging out ends the session."""
        # Arrange
        register_and_login(client, "logout@example.com")
        assert client.get("/api/auth/me").status_code == 200

        # Act
        logout_response = client.post("/api/auth/logout")

        # Assert
        assert logout_response.status_code == 204
        assert client.get("/api/auth/me").status_code == 401

    def test_logout_without_a_session_returns_401(self, client):
        # Arrange / Act
        response = client.post("/api/auth/logout")

        # Assert
        assert response.status_code == 401
