"""Tests for Network.download: streaming to .part, checks and atomic rename."""

from __future__ import annotations

import gzip
from collections.abc import Iterator
from pathlib import Path

import pytest
import requests

from chronodownloader.net import Cause, RequestFailed
from chronodownloader.net.client import DRAIN_BYTES
from chronodownloader.settings import AnnasQuota

from .conftest import NetworkFactory
from .support import (
    SLOT,
    FakeCoordinator,
    Reply,
    ScriptedServer,
    ScriptedSession,
    response,
    settings_with,
)

PDF = b"%PDF-1.4\n" + b"x" * 200_000
PDF_TYPE = {"Content-Type": "application/pdf"}


def _files(folder: Path) -> list[str]:
    return sorted(path.name for path in folder.iterdir()) if folder.exists() else []


def test_a_complete_download_is_renamed_from_its_part_file(
    tmp_path: Path,
    server: ScriptedServer,
    coordinator: FakeCoordinator,
    make_network: NetworkFactory,
) -> None:
    url = server.script("/book.pdf", Reply(200, PDF, PDF_TYPE))
    part = tmp_path / "staging" / "book.pdf.part"
    outcome = make_network(settings_with()).download("mdz", url, part, slot=SLOT)
    assert outcome.path == tmp_path / "staging" / "book.pdf"
    assert outcome.path.read_bytes() == PDF
    assert (outcome.size, outcome.extension) == (len(PDF), ".pdf")
    assert outcome.insecure is False
    assert _files(tmp_path / "staging") == ["book.pdf"]
    assert coordinator.successes == ["mdz"]
    assert coordinator.reservations[0].slot == SLOT


def test_a_midstream_drop_is_retried_and_leaves_no_part_file(
    tmp_path: Path,
    server: ScriptedServer,
    coordinator: FakeCoordinator,
    make_network: NetworkFactory,
) -> None:
    url = server.script(
        "/book.pdf",
        Reply(200, PDF, PDF_TYPE, send_bytes=1000),
        Reply(200, PDF, PDF_TYPE),
    )
    part = tmp_path / "book.pdf.part"
    outcome = make_network(settings_with()).download("mdz", url, part, slot=SLOT)
    assert outcome.path.read_bytes() == PDF
    assert server.hits("/book.pdf") == 2
    assert len(coordinator.reservations) == 2
    assert _files(tmp_path) == ["book.pdf"]


def test_a_midstream_drop_on_every_attempt_leaves_nothing(
    tmp_path: Path,
    server: ScriptedServer,
    coordinator: FakeCoordinator,
    make_network: NetworkFactory,
) -> None:
    url = server.script("/book.pdf", Reply(200, PDF, PDF_TYPE, send_bytes=1000))
    with pytest.raises(RequestFailed) as excinfo:
        make_network(settings_with(max_attempts=2)).download(
            "mdz", url, tmp_path / "book.pdf.part", slot=SLOT
        )
    assert excinfo.value.cause is Cause.TRANSIENT
    assert server.hits("/book.pdf") == 2
    assert _files(tmp_path) == []
    assert coordinator.failures == [("mdz", "transient")] * 2


@pytest.mark.parametrize(
    "error",
    [
        requests.exceptions.SSLError("certificate verify failed"),
        requests.exceptions.ConnectionError("Connection refused"),
    ],
)
def test_an_error_while_reading_the_body_keeps_the_quota_unit(
    error: requests.exceptions.RequestException,
    tmp_path: Path,
    coordinator: FakeCoordinator,
    make_network: NetworkFactory,
) -> None:
    session = ScriptedSession(response(200, [b"%PDF-1.4 part"], PDF_TYPE, error=error))
    settings = settings_with(
        "annas_archive", quota=AnnasQuota(daily_limit=5), max_attempts=1
    )
    with pytest.raises(RequestFailed):
        make_network(settings, session_factory=lambda: session).download(
            "annas_archive",
            "https://annas.example/fast.pdf",
            tmp_path / "fast.pdf.part",
            slot=SLOT,
            quota=True,
        )
    assert coordinator.quota_used["annas_archive"] == 1
    assert coordinator.released == []
    assert _files(tmp_path) == []


@pytest.mark.parametrize(
    ("chunks", "headers"),
    [
        pytest.param(
            [b"%PDF-1.4 only part"],
            {**PDF_TYPE, "Content-Length": "100000"},
            id="short",
        ),
        pytest.param([], PDF_TYPE, id="empty"),
    ],
)
def test_an_incomplete_body_is_discarded(
    chunks: list[bytes],
    headers: dict[str, str],
    tmp_path: Path,
    make_network: NetworkFactory,
) -> None:
    session = ScriptedSession(response(200, chunks, headers))
    with pytest.raises(RequestFailed) as excinfo:
        make_network(settings_with(), session_factory=lambda: session).download(
            "mdz", "https://example.org/book.pdf", tmp_path / "book.pdf.part", slot=SLOT
        )
    assert excinfo.value.cause is Cause.INCOMPLETE
    assert len(session.calls) == 1
    assert _files(tmp_path) == []


def test_a_content_encoded_body_is_not_checked_against_its_length(
    tmp_path: Path, server: ScriptedServer, make_network: NetworkFactory
) -> None:
    packed = gzip.compress(PDF)
    url = server.script(
        "/book.pdf", Reply(200, packed, {**PDF_TYPE, "Content-Encoding": "gzip"})
    )
    outcome = make_network(settings_with()).download(
        "mdz", url, tmp_path / "book.pdf.part", slot=SLOT
    )
    assert outcome.path.read_bytes() == PDF
    assert outcome.size == len(PDF) != len(packed)


def test_html_where_a_pdf_was_expected_is_invalid(
    tmp_path: Path,
    server: ScriptedServer,
    coordinator: FakeCoordinator,
    make_network: NetworkFactory,
) -> None:
    page = b"<!DOCTYPE html><html><body>Error</body></html>"
    url = server.script("/book.pdf", Reply(200, page, {"Content-Type": "text/html"}))
    with pytest.raises(RequestFailed) as excinfo:
        make_network(settings_with()).download(
            "mdz", url, tmp_path / "book.pdf.part", slot=SLOT
        )
    assert excinfo.value.cause is Cause.INVALID_PAYLOAD
    assert "HTML" in excinfo.value.detail
    assert server.hits("/book.pdf") == 1
    assert _files(tmp_path) == []
    assert coordinator.successes == ["mdz"]


def test_a_challenge_page_is_blocked(
    tmp_path: Path,
    server: ScriptedServer,
    coordinator: FakeCoordinator,
    make_network: NetworkFactory,
) -> None:
    page = b"<html><head><title>Just a moment...</title></head></html>"
    url = server.script("/p.jpg", Reply(200, page, {"Content-Type": "text/html"}))
    with pytest.raises(RequestFailed) as excinfo:
        make_network(settings_with()).download(
            "mdz", url, tmp_path / "p.jpg.part", slot=SLOT
        )
    assert excinfo.value.cause is Cause.BLOCKED
    assert coordinator.failures == [("mdz", "blocked")]
    assert _files(tmp_path) == []


def test_a_generic_type_is_resolved_from_the_bytes(
    tmp_path: Path, server: ScriptedServer, make_network: NetworkFactory
) -> None:
    url = server.script(
        "/cgi/data.fcgi", Reply(200, PDF, {"Content-Type": "application/octet-stream"})
    )
    outcome = make_network(settings_with()).download(
        "mdz", url, tmp_path / "object.part", slot=SLOT
    )
    assert outcome.extension == ".pdf"
    assert outcome.path == tmp_path / "object"


def test_an_interrupt_midstream_leaves_no_file(
    tmp_path: Path, make_network: NetworkFactory
) -> None:
    session = ScriptedSession(
        response(200, [b"%PDF-1.4 partial data"], PDF_TYPE, error=KeyboardInterrupt())
    )
    with pytest.raises(KeyboardInterrupt):
        make_network(settings_with(), session_factory=lambda: session).download(
            "mdz", "https://example.org/book.pdf", tmp_path / "book.pdf.part", slot=SLOT
        )
    assert _files(tmp_path) == []


class _CountingRaw:
    """A body that counts the bytes read from it."""

    def __init__(self, chunks: list[bytes]) -> None:
        self._chunks = chunks
        self.read = 0

    def stream(
        self, amt: int | None = None, decode_content: bool = True
    ) -> Iterator[bytes]:
        for chunk in self._chunks:
            self.read += len(chunk)
            yield chunk

    def close(self) -> None:
        """Nothing to release."""


@pytest.mark.parametrize(
    ("status", "declared", "chunks", "drained"),
    [
        pytest.param(404, "20", [b"x" * 20], 20, id="small"),
        pytest.param(404, str(DRAIN_BYTES + 1), [b"x" * 8192] * 9, 0, id="large"),
        pytest.param(404, None, [b"x" * 20], 0, id="undeclared"),
        pytest.param(404, "20", [b"x" * 8192] * 20, DRAIN_BYTES + 8192, id="endless"),
        pytest.param(503, "20", [b"x" * 20], 0, id="unexpected"),
    ],
)
def test_an_expected_refusal_is_read_only_when_small(
    status: int,
    declared: str | None,
    chunks: list[bytes],
    drained: int,
    tmp_path: Path,
    make_network: NetworkFactory,
) -> None:
    built: list[requests.Response] = []
    raw = _CountingRaw(chunks)

    def refused() -> requests.Response:
        answer = response(
            status, headers={} if declared is None else {"Content-Length": declared}
        )()
        answer.raw = raw
        built.append(answer)
        return answer

    session = ScriptedSession(refused)
    with pytest.raises(RequestFailed) as excinfo:
        make_network(
            settings_with(max_attempts=1), session_factory=lambda: session
        ).download(
            "mdz",
            "https://example.org/p.jpg",
            tmp_path / "p.jpg.part",
            slot=SLOT,
            final_statuses=frozenset({400, 404, 410}),
        )
    assert excinfo.value.status == status
    assert raw.read == drained
    assert built[0]._content_consumed is (drained == 20)


def test_the_target_must_be_a_part_file(
    tmp_path: Path, make_network: NetworkFactory
) -> None:
    with pytest.raises(ValueError, match=r"\.part"):
        make_network(settings_with()).download(
            "mdz", "https://example.org/b.pdf", tmp_path / "b.pdf", slot=SLOT
        )
