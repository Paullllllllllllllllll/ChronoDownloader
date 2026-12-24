"""Selection and preference order of a manifest's renderings."""

from __future__ import annotations

from typing import Any

from chronodownloader.iiif import Rendering, select_renderings


def _urls(
    manifest: dict[str, Any], whitelist: tuple[str, ...] | None = None
) -> list[str]:
    selected = (
        select_renderings(manifest)
        if whitelist is None
        else select_renderings(manifest, whitelist)
    )
    return [rendering.url for rendering in selected]


def _manifest(*renderings: dict[str, Any]) -> dict[str, Any]:
    return {"rendering": list(renderings)}


class TestRenderingSelection:
    def test_declared_format_outranks_the_url_suffix(self) -> None:
        manifest = _manifest(
            {"@id": "https://example.org/book.pdf", "format": "application/pdf"},
            {"@id": "https://example.org/book.epub", "format": "application/epub+zip"},
        )
        assert _urls(manifest, ("application/epub+zip",)) == [
            "https://example.org/book.epub"
        ]

    def test_url_suffix_still_rescues_an_undeclared_format(self) -> None:
        manifest = _manifest(
            {"@id": "https://example.org/book.pdf"},
            {"id": "https://example.org/other.pdf", "type": "Text"},
        )
        assert _urls(manifest) == [
            "https://example.org/book.pdf",
            "https://example.org/other.pdf",
        ]

    def test_respects_whitelist(self) -> None:
        manifest = _manifest(
            {"@id": "https://example.com/pdf", "format": "application/pdf"},
            {"@id": "https://example.com/html", "format": "text/html"},
        )
        assert _urls(manifest) == ["https://example.com/pdf"]

    def test_selection_records_format_and_label(self) -> None:
        manifest = _manifest(
            {
                "@id": "https://example.org/v.pdf",
                "format": "Application/PDF",
                "label": {"en": ["Download as PDF"]},
            }
        )
        assert select_renderings(manifest) == [
            Rendering("https://example.org/v.pdf", "application/pdf", "Download as PDF")
        ]


class TestSequenceLevelRenderings:
    def test_sequence_level_pdf_is_collected(self) -> None:
        manifest = {
            "@context": "http://iiif.io/api/presentation/2/context.json",
            "sequences": [
                {
                    "@type": "sc:Sequence",
                    "rendering": {
                        "@id": "https://example.org/volume.pdf",
                        "format": "application/pdf",
                        "label": "Download as PDF",
                    },
                    "canvases": [],
                }
            ],
        }
        assert _urls(manifest) == ["https://example.org/volume.pdf"]

    def test_manifest_level_renderings_come_first(self) -> None:
        manifest = {
            "rendering": [
                {"@id": "https://example.org/top.pdf", "format": "application/pdf"}
            ],
            "sequences": [
                {
                    "rendering": [
                        {
                            "@id": "https://example.org/seq.pdf",
                            "format": "application/pdf",
                        }
                    ]
                }
            ],
        }
        assert _urls(manifest) == [
            "https://example.org/top.pdf",
            "https://example.org/seq.pdf",
        ]

    def test_duplicate_rendering_across_levels_is_selected_once(self) -> None:
        shared = {"@id": "https://example.org/vol.pdf", "format": "application/pdf"}
        manifest = {"rendering": [shared], "sequences": [{"rendering": [shared]}]}
        assert _urls(manifest) == ["https://example.org/vol.pdf"]


class TestRenderingPriority:
    def test_undeclared_formats_rank_by_url_suffix(self) -> None:
        manifest = _manifest(
            {"@id": "https://example.org/viewer", "format": "text/html"},
            {"@id": "https://example.org/book.epub"},
            {"@id": "https://example.org/plain.pdf"},
        )
        assert _urls(manifest) == [
            "https://example.org/plain.pdf",
            "https://example.org/book.epub",
        ]

    def test_reordered_whitelist_reorders_the_candidates(self) -> None:
        manifest = _manifest(
            {"@id": "https://example.org/book.pdf", "format": "application/pdf"},
            {"@id": "https://example.org/book.epub", "format": "application/epub+zip"},
        )
        whitelist = ("application/epub+zip", "application/pdf")
        assert _urls(manifest, whitelist)[0] == "https://example.org/book.epub"


class TestMalformedRenderingEntries:
    def test_list_valued_format_still_binds_the_whitelist(self) -> None:
        manifest = _manifest(
            {"@id": "https://example.org/book.pdf", "format": ["application/pdf"]}
        )
        assert _urls(manifest, ("application/epub+zip",)) == []

    def test_non_string_format_falls_back_to_the_url_suffix(self) -> None:
        manifest = _manifest(
            {"@id": "https://example.org/book.pdf", "format": {"a": 1}}
        )
        assert _urls(manifest) == ["https://example.org/book.pdf"]

    def test_entries_without_a_string_url_are_skipped(self) -> None:
        manifest = _manifest(
            {"@id": 7, "format": "application/pdf"},
            {"format": "application/pdf"},
            {"@id": "https://example.org/book.pdf", "format": "application/pdf"},
        )
        manifest["rendering"].append("junk")
        assert _urls(manifest) == ["https://example.org/book.pdf"]
