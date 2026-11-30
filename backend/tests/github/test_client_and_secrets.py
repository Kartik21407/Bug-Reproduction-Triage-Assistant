"""Tests for the GitHub client's request handling (app/github/client.py,
DR-09) and the encryption of stored secrets (app/security.py, US-26
criterion 3). The network is never touched."""

import io
import json
import urllib.error

import pytest
from cryptography.fernet import Fernet

from app.config import get_settings
from app.github import client
from app.security import (
    SecretStoreUnavailableError,
    SecretUnreadableError,
    decrypt_secret,
    encrypt_secret,
)

# Captured at import time, before the autouse fixture in conftest.py swaps
# `_send` for one that refuses every call.
REAL_SEND = client._send


class TestErrors:
    @pytest.mark.parametrize(
        ("status", "headers", "expected"),
        [
            (401, {}, "GitHub did not accept this token."),
            (429, {}, "rate limit"),
            (403, {"x-ratelimit-remaining": "0"}, "rate limit"),
            (403, {}, "Issues: Read and write"),
            (404, {}, "could not find this repository"),
            (410, {}, "Issues are switched off"),
            (422, {}, "rejected the issue: Validation Failed"),
            (500, {}, "error (500)"),
        ],
    )
    def test_each_github_refusal_becomes_a_readable_message(
        self, monkeypatch, status, headers, expected
    ):
        monkeypatch.setattr(
            client, "_send", lambda *a: (status, headers, {"message": "Validation Failed"})
        )

        with pytest.raises(client.GitHubError) as raised:
            client.create_issue("t", "o/r", "title", "body", [])

        assert expected in raised.value.message
        assert raised.value.status == status

    def test_an_invalid_token_is_its_own_error_type(self, monkeypatch):
        monkeypatch.setattr(client, "_send", lambda *a: (401, {}, None))

        with pytest.raises(client.GitHubAuthError):
            client.authenticated_login("t")

    def test_no_message_ever_contains_the_token(self, monkeypatch):
        monkeypatch.setattr(client, "_send", lambda *a: (403, {}, {"message": "nope"}))

        with pytest.raises(client.GitHubError) as raised:
            client.create_issue("secret-token-value", "o/r", "t", "b", [])

        assert "secret-token-value" not in raised.value.message


class TestRepositoryPages:
    def test_every_page_is_followed(self, monkeypatch):
        pages = {
            "first": (
                200,
                {"link": '<https://api.github.com/next>; rel="next"'},
                [{"full_name": "b/two", "has_issues": True}],
            ),
            "https://api.github.com/next": (200, {}, [{"full_name": "a/one", "has_issues": True}]),
        }

        def fake(method, url, token, body):
            return pages["first"] if "user/repos" in url else pages[url]

        monkeypatch.setattr(client, "_send", fake)

        names = [r.full_name for r in client.issue_repositories("t")]

        assert names == ["a/one", "b/two"]


class _Response(io.BytesIO):
    def __init__(self, status, payload, headers):
        super().__init__(json.dumps(payload).encode())
        self.status = status
        self.headers = headers

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class TestSend:
    """`_send` is the one function that touches the network. Only
    `urlopen` is faked here, so the request building and response decoding
    run for real."""

    def test_a_request_carries_the_token_version_and_json_body(self, monkeypatch):
        sent = []

        def fake_urlopen(request, timeout):
            sent.append((request, timeout))
            return _Response(201, {"number": 1}, {"X-OAuth-Scopes": "repo"})

        monkeypatch.setattr(client.urllib.request, "urlopen", fake_urlopen)

        status, headers, data = REAL_SEND("POST", "https://api.github.com/x", "tok", {"a": 1})

        assert (status, headers, data) == (201, {"x-oauth-scopes": "repo"}, {"number": 1})
        request, timeout = sent[0]
        assert request.get_method() == "POST"
        assert request.get_header("Authorization") == "Bearer tok"
        assert request.get_header("X-github-api-version") == "2022-11-28"
        assert json.loads(request.data) == {"a": 1}
        assert timeout == client._TIMEOUT_SECONDS

    def test_a_get_sends_no_body(self, monkeypatch):
        sent = []

        def fake_urlopen(request, timeout):
            sent.append(request)
            return _Response(200, [], {})

        monkeypatch.setattr(client.urllib.request, "urlopen", fake_urlopen)

        REAL_SEND("GET", "https://api.github.com/user", "tok", None)

        assert sent[0].data is None

    def test_an_http_error_is_returned_with_its_json_message(self, monkeypatch):
        def fake_urlopen(request, timeout):
            raise urllib.error.HTTPError(
                "https://api.github.com/x",
                404,
                "Not Found",
                {"X-RateLimit-Remaining": "10"},
                io.BytesIO(b'{"message": "Not Found"}'),
            )

        monkeypatch.setattr(client.urllib.request, "urlopen", fake_urlopen)

        result = REAL_SEND("GET", "https://api.github.com/x", "tok", None)

        assert result == (404, {"x-ratelimit-remaining": "10"}, {"message": "Not Found"})

    def test_an_http_error_whose_body_is_not_json_has_no_data(self, monkeypatch):
        def fake_urlopen(request, timeout):
            raise urllib.error.HTTPError(
                "https://api.github.com/x", 502, "Bad Gateway", {}, io.BytesIO(b"<html>")
            )

        monkeypatch.setattr(client.urllib.request, "urlopen", fake_urlopen)

        assert REAL_SEND("GET", "https://api.github.com/x", "tok", None) == (502, {}, None)

    @pytest.mark.parametrize(
        "failure", [urllib.error.URLError("no route to host"), TimeoutError("timed out")]
    )
    def test_github_out_of_reach_is_a_status_0_error_without_the_token(self, monkeypatch, failure):
        def fake_urlopen(request, timeout):
            raise failure

        monkeypatch.setattr(client.urllib.request, "urlopen", fake_urlopen)

        with pytest.raises(client.GitHubError) as raised:
            REAL_SEND("GET", "https://api.github.com/x", "secret-token", None)

        assert raised.value.status == 0
        assert "Could not reach GitHub" in raised.value.message
        assert "secret-token" not in raised.value.message


class TestSecrets:
    def test_a_secret_round_trips_and_is_not_stored_in_plain_text(self):
        ciphertext = encrypt_secret("ghp_example")

        assert "ghp_example" not in ciphertext
        assert decrypt_secret(ciphertext) == "ghp_example"

    def test_without_a_key_nothing_can_be_stored(self, monkeypatch):
        monkeypatch.setattr(get_settings(), "token_encryption_key", "")

        with pytest.raises(SecretStoreUnavailableError):
            encrypt_secret("x")

    def test_a_secret_stored_under_another_key_is_unreadable(self, monkeypatch):
        ciphertext = encrypt_secret("x")
        monkeypatch.setattr(get_settings(), "token_encryption_key", Fernet.generate_key().decode())

        with pytest.raises(SecretUnreadableError):
            decrypt_secret(ciphertext)
