"""Tests for net/classify.py and net/credentials.py."""

from __future__ import annotations

from datetime import UTC, datetime
from email.utils import format_datetime

import pytest
import requests

from chronodownloader.net.classify import (
    backoff_seconds,
    classify_exception,
    is_challenge,
    is_connect_failure,
    retry_after_seconds,
    status_failure,
)
from chronodownloader.net.credentials import (
    credential_values,
    redact_text,
    redact_url,
    request_carries_credential,
)
from chronodownloader.net.errors import Cause

NOW = 1_800_000_000.0


def test_credential_values_lists_query_and_header_secrets() -> None:
    values = credential_values(
        "https://x.org/api?md5=abc&key=SECRETKEY",
        {"Authorization": "Bearer TOKEN1", "Accept": "text/html"},
    )
    assert set(values) == {"SECRETKEY", "Bearer TOKEN1", "TOKEN1"}
    assert values[0] == "Bearer TOKEN1"


def _http_date(seconds: float) -> str:
    return format_datetime(datetime.fromtimestamp(seconds, UTC), usegmt=True)


class TestRetryAfter:
    @pytest.mark.parametrize(
        ("value", "seconds"),
        [
            ("7", 7.0),
            (" 2.5 ", 2.5),
            (_http_date(NOW + 30), 30.0),
            ("-5", 0.0),
            ("600", 60.0),
            (_http_date(NOW - 30), 0.0),
            (_http_date(NOW + 900), 60.0),
            (None, None),
            ("soon", None),
            ("nan", None),
        ],
    )
    def test_value_is_read_and_clamped(
        self, value: str | None, seconds: float | None
    ) -> None:
        assert retry_after_seconds(value, max_s=60.0, now=NOW) == seconds


def test_backoff_grows_and_is_capped() -> None:
    waits = [
        backoff_seconds(attempt, base_s=1.5, multiplier=2.0, max_s=5.0)
        for attempt in (1, 2, 3)
    ]
    assert waits == [1.5, 3.0, 5.0]
    assert backoff_seconds(5000, base_s=1.0, multiplier=10.0, max_s=9.0) == 9.0


class TestStatusFailure:
    @pytest.mark.parametrize(
        ("status", "cause"),
        [
            (401, Cause.BLOCKED),
            (403, Cause.BLOCKED),
            (451, Cause.BLOCKED),
            (404, Cause.NOT_FOUND),
            (410, Cause.NOT_FOUND),
            (400, Cause.REJECTED),
            (422, Cause.REJECTED),
            (429, Cause.TRANSIENT),
            (500, Cause.TRANSIENT),
            (503, Cause.TRANSIENT),
            (522, Cause.TRANSIENT),
        ],
    )
    def test_causes(self, status: int, cause: Cause) -> None:
        failure = status_failure(status, {}, max_backoff_s=60.0, now=NOW)
        assert failure is not None
        assert (failure.cause, failure.status, failure.sent) == (cause, status, True)

    @pytest.mark.parametrize("status", [200, 304])
    def test_success(self, status: int) -> None:
        assert status_failure(status, {}, max_backoff_s=60.0, now=NOW) is None

    def test_retry_after_only_on_429_and_503(self) -> None:
        headers = {"Retry-After": "4"}
        for status in (429, 503):
            failure = status_failure(status, headers, max_backoff_s=60.0, now=NOW)
            assert failure is not None and failure.retry_after_s == 4.0
        failure = status_failure(500, headers, max_backoff_s=60.0, now=NOW)
        assert failure is not None and failure.retry_after_s is None


class TestChallenge:
    @pytest.mark.parametrize(
        "title",
        ["Verify you are human - CAPTCHA", "Just a moment...", "Attention Required!"],
    )
    def test_challenge_titles(self, title: str) -> None:
        body = f"<html><head><title>{title}</title></head></html>".encode()
        assert is_challenge({"Content-Type": "text/html"}, body)

    def test_a_page_loading_recaptcha_is_not_a_challenge(self) -> None:
        body = (
            b"<html><head><title>Search results</title>"
            b'<script src="https://www.google.com/recaptcha/api.js"></script>'
        )
        assert not is_challenge({"Content-Type": "text/html"}, body)

    def test_non_html_is_not_a_challenge(self) -> None:
        assert not is_challenge(
            {"Content-Type": "application/json"}, b"<title>captcha</title>"
        )


@pytest.mark.parametrize(
    ("exc", "connect"),
    [
        *(
            (requests.exceptions.ConnectionError(message), True)
            for message in (
                "Failed to establish a new connection: [Errno 111] Connection refused",
                "NewConnectionError: [WinError 10061] actively refused it",
                "[Errno 101] Network is unreachable",
                "ConnectTimeoutError(Connection to sru.gbv.de timed out.)",
            )
        ),
        (
            requests.exceptions.ConnectionError(
                "Connection aborted, RemoteDisconnected"
            ),
            False,
        ),
        (requests.exceptions.ConnectionError("Connection reset by peer"), False),
        (requests.exceptions.ReadTimeout("Read timed out. (read timeout=30)"), False),
        (requests.exceptions.ChunkedEncodingError("incomplete chunked read"), False),
    ],
)
def test_only_an_unreached_host_is_a_connect_failure(
    exc: requests.exceptions.RequestException, connect: bool
) -> None:
    """A connect failure gets the short attempt budget, anything later the full one."""
    assert is_connect_failure(exc) is connect


class TestClassifyException:
    @pytest.mark.parametrize(
        ("message", "sent"),
        [
            ("certificate verify failed", False),
            ("[SSL: DECRYPTION_FAILED_OR_BAD_RECORD_MAC]", True),
        ],
    )
    def test_only_a_certificate_verdict_means_nothing_was_sent(
        self, message: str, sent: bool
    ) -> None:
        failure = classify_exception(requests.exceptions.SSLError(message))
        assert (failure.cause, failure.sent) == (Cause.SSL, sent)

    def test_errors_after_the_response_started_count_as_sent(self) -> None:
        for exc in (
            requests.exceptions.SSLError("certificate verify failed"),
            requests.exceptions.ConnectionError("Connection refused"),
            requests.exceptions.ChunkedEncodingError("IncompleteRead"),
        ):
            failure = classify_exception(exc, after_response=True)
            assert (failure.sent, failure.connect) == (True, False), exc

    def test_read_timeout_was_sent(self) -> None:
        failure = classify_exception(requests.exceptions.ReadTimeout("read timed out"))
        assert (failure.cause, failure.connect, failure.sent) == (
            Cause.TRANSIENT,
            False,
            True,
        )

    @pytest.mark.parametrize(
        "exc",
        [
            requests.exceptions.MissingSchema("no schema"),
            requests.exceptions.InvalidSchema("no adapter"),
            requests.exceptions.InvalidURL("invalid label"),
            requests.exceptions.URLRequired("no url"),
        ],
    )
    def test_invalid_url(self, exc: requests.exceptions.RequestException) -> None:
        assert classify_exception(exc).cause is Cause.INVALID_URL


class TestCredentialDetection:
    """Name-based detection guarding the insecure-retry downgrade."""

    @pytest.mark.parametrize(
        ("url", "params", "headers"),
        [
            ("https://x.example/api?md5=abc&key=s3cr3t", None, None),
            ("https://x.example/api", {"md5": "abc", "api_key": "s3cr3t"}, None),
            *(
                ("https://x.example/a", {name: "v"}, None)
                for name in (
                    "access_token",
                    "clientSecret",
                    "sig",
                    "url-signature",
                    "pwd",
                    "oauth_consumer_key",
                )
            ),
            ("https://x.example/m?wskey=s3cr3t", None, None),
            ("https://x.example/m", {"wskey": "s3cr3t"}, None),
            ("https://x.example/a", None, {"Authorization": "Bearer t"}),
            ("https://x.example/a", None, {"X-Api-Key": "t"}),
        ],
    )
    def test_a_credential_is_detected(
        self,
        url: str,
        params: dict[str, str] | None,
        headers: dict[str, str] | None,
    ) -> None:
        assert request_carries_credential(url, params, headers)

    def test_europeana_guid_campaign_is_redacted(self) -> None:
        """Europeana echoes the key in each guid's utm_campaign."""
        guid = "https://www.europeana.eu/item/1/x?utm_source=api&utm_campaign=s3cr3t"
        assert "s3cr3t" not in redact_text(f"stored {guid}")

    def test_plain_request_carries_no_credential(self) -> None:
        assert not request_carries_credential(
            "https://x.example/api?q=cookbook&page=2",
            {"format": "json"},
            {"Accept": "application/json", "User-Agent": "chrono"},
        )

    def test_empty_values_do_not_count(self) -> None:
        assert not request_carries_credential(
            "https://x.example/api", {"key": ""}, {"Authorization": ""}
        )


class TestRedactUrl:
    def test_wskey_value_is_masked(self) -> None:
        redacted = redact_url(
            "https://iiif.europeana.eu/presentation/1/manifest?wskey=SECRET&fmt=3"
        )
        assert "SECRET" not in redacted
        assert "fmt=3" in redacted

    @pytest.mark.parametrize(
        "url",
        [
            "https://x.example/api?q=cookbook&page=2",
            "https://x.example/iiif/manifest.json",
        ],
    )
    def test_a_url_without_secrets_is_unchanged(self, url: str) -> None:
        assert redact_url(url) == url

    def test_malformed_url_is_masked_as_text(self) -> None:
        assert (
            redact_url("http://[::1/broken?key=x&q=1")
            == "http://[::1/broken?key=***&q=1"
        )

    def test_user_information_is_masked(self) -> None:
        redacted = redact_url("https://user:hunter2@x.example/a?q=1")
        assert redacted == "https://***@x.example/a?q=1"


class TestRedactText:
    def test_exception_text_loses_query_secrets_and_userinfo(self) -> None:
        text = (
            "HTTPSConnectionPool(host='api.europeana.eu', port=443): Max retries "
            "exceeded with url: /record?wskey=SECRET&rows=5 (Caused by x) "
            "https://bob:pw@x.example/?token=T0K"
        )
        redacted = redact_text(text)
        for secret in ("SECRET", "pw", "T0K"):
            assert secret not in redacted
        assert "rows=5" in redacted

    def test_plain_text_is_unchanged(self) -> None:
        text = "Read timed out. (read timeout=30) /search?q=cookbook&page=2"
        assert redact_text(text) == text
