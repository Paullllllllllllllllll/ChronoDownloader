"""Tests for net/payload.py: content types, magic bytes, lengths and sniffing."""

from __future__ import annotations

import pytest

from chronodownloader.net.payload import (
    extension_for_content_type,
    magic_mismatch,
    parse_content_length,
    sniff_extension,
)


class TestExtensionForContentType:
    @pytest.mark.parametrize(
        ("content_type", "extension"),
        [
            ("application/pdf", ".pdf"),
            ("application/epub+zip", ".epub"),
            ("image/jpeg", ".jpg"),
            ("image/png", ".png"),
            ("application/json; charset=utf-8", ".json"),
            ("Application/PDF", ".pdf"),
        ],
    )
    def test_known_types(self, content_type: str, extension: str) -> None:
        assert extension_for_content_type(content_type) == extension

    def test_unknown_and_generic_types_give_none(self) -> None:
        assert extension_for_content_type("application/unknown") == ""
        assert extension_for_content_type("application/octet-stream") == ""


@pytest.mark.parametrize(
    ("extension", "head", "reason"),
    [
        (".pdf", b"%PDF-1.4 test content", ""),
        (".epub", b"PK\x03\x04 test content", ""),
        (".pdf", b"<!DOCTYPE html><html>Error page</html>", "HTML"),
        (".epub", b"<!DOCTYPE html><html><body>Error</body></html>", "HTML"),
        (".pdf", b"\x00\x01binary", "magic bytes"),
        (".jpg", b"random bytes", ""),
    ],
)
def test_magic_mismatch(extension: str, head: bytes, reason: str) -> None:
    found = magic_mismatch(extension, head)
    assert reason in found if reason else found == ""


@pytest.mark.parametrize(
    ("value", "length"),
    [("1024", 1024), ("0", 0), (None, None), ("abc", None), ("-5", None)],
)
def test_parse_content_length(value: str | None, length: int | None) -> None:
    assert parse_content_length(value) == length


class TestSniffExtension:
    def test_documents_and_images(self) -> None:
        assert sniff_extension(b"%PDF-1.7\n%\xe2\xe3") == ".pdf"
        assert sniff_extension(b"\x89PNG\r\n\x1a\n" + b"\x00" * 8) == ".png"
        assert sniff_extension(b"\xff\xd8\xff\xe0JFIF") == ".jpg"
        assert sniff_extension(b"II*\x00\x08\x00") == ".tif"
        assert sniff_extension(b"MM\x00*\x00\x00") == ".tif"
        assert sniff_extension(b"\x00\x00\x00\x0cjP  \r\n\x87\n") == ".jp2"
        assert sniff_extension(b"\xff\x4f\xff\x51\x00") == ".jp2"

    def test_epub_is_told_apart_from_a_plain_zip(self) -> None:
        epub = b"PK\x03\x04" + b"\x00" * 26 + b"mimetypeapplication/epub+zip"
        assert sniff_extension(epub) == ".epub"
        assert sniff_extension(b"PK\x03\x04\x14\x00\x00\x00" + b"\x00" * 24) == ".zip"

    def test_unknown_and_empty_payloads(self) -> None:
        assert sniff_extension(b"") == ""
        assert sniff_extension(b"not a recognizable payload at all") == ""
