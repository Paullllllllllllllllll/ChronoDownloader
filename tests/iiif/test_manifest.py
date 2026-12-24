"""Manifest parsing: each canvas's download source and label, and metadata."""

from __future__ import annotations

from typing import Any

import pytest

from chronodownloader.iiif import (
    Canvas,
    PageSource,
    extract_canvases,
    extract_manifest_metadata,
)

BASE = "https://example.org/iiif/img1"
ALT = "https://example.org/iiif/alt"
PAGE = "https://example.org/p1.jpg"
FULL_URL = f"{BASE}/full/max/0/default.jpg"
SERVICE = PageSource("service", BASE)
DIRECT = PageSource("direct", PAGE)


def _v2(*resources: Any) -> dict[str, Any]:
    return {
        "sequences": [
            {"canvases": [{"images": [{"resource": res}]} for res in resources]}
        ]
    }


def _v3(*bodies: Any) -> dict[str, Any]:
    return {"items": [{"items": [{"items": [{"body": body}]}]} for body in bodies]}


def _sources(manifest: dict[str, Any]) -> list[PageSource | None]:
    return [canvas.source for canvas in extract_canvases(manifest)]


@pytest.mark.parametrize(
    ("manifest", "source"),
    [
        pytest.param(
            _v2({"@id": PAGE, "service": {"@id": BASE}}),
            SERVICE,
            id="v2-service-wins-over-image-url",
        ),
        pytest.param(_v2({"service": {"id": BASE}}), SERVICE, id="v2-plain-id"),
        pytest.param(
            _v2({"service": [{"profile": "auth"}, {"@id": BASE}, {"@id": ALT}]}),
            SERVICE,
            id="v2-service-list",
        ),
        pytest.param(
            _v2({"service": ["junk", {"label": "no id"}], "@id": FULL_URL}),
            SERVICE,
            id="v2-base-from-image-url",
        ),
        pytest.param(
            _v2(
                {
                    "@type": "oa:Choice",
                    "default": {"service": {"@id": BASE}},
                    "item": [{"service": {"@id": ALT}}],
                }
            ),
            SERVICE,
            id="v2-choice",
        ),
        pytest.param(_v2({"@id": PAGE}), DIRECT, id="v2-direct"),
        pytest.param(_v3({"service": {"@id": BASE}}), SERVICE, id="v3-service-dict"),
        pytest.param(
            _v3({"service": [{"type": "AuthCookieService1"}, {"id": BASE}]}),
            SERVICE,
            id="v3-service-list",
        ),
        pytest.param(_v3([{"service": [{"id": BASE}]}]), SERVICE, id="v3-body-list"),
        pytest.param(
            _v3(
                {
                    "type": "Choice",
                    "items": [{"service": [{"id": BASE}]}, {"service": [{"id": ALT}]}],
                }
            ),
            SERVICE,
            id="v3-choice",
        ),
        pytest.param(_v3({"id": FULL_URL}), SERVICE, id="v3-base-from-image-url"),
        pytest.param(_v3({"id": PAGE}), DIRECT, id="v3-direct"),
    ],
)
def test_canvas_source_per_manifest_shape(
    manifest: dict[str, Any], source: PageSource
) -> None:
    assert _sources(manifest) == [source]


@pytest.mark.parametrize(
    ("manifest", "sources"),
    [
        pytest.param({}, [], id="empty-manifest"),
        pytest.param(_v2({"label": "no id"}), [None], id="v2-no-source"),
        pytest.param(_v2("not-a-resource"), [None], id="v2-resource-no-mapping"),
        pytest.param(
            {"sequences": [{"canvases": [{"images": []}]}]}, [None], id="v2-no-images"
        ),
        pytest.param(
            {"sequences": [{"canvases": [{"images": {"0": {}}}, "junk"]}]},
            [None],
            id="v2-images-no-list",
        ),
        pytest.param(_v3(["not-a-body"], []), [None, None], id="v3-body-no-mapping"),
        pytest.param({"items": [{"items": []}]}, [None], id="v3-no-annotation-page"),
        pytest.param(
            {"items": [{"items": [{"items": []}]}]}, [None], id="v3-no-annotation"
        ),
        pytest.param({"items": "broken"}, [], id="v3-items-no-list"),
    ],
)
def test_missing_and_malformed_entries_have_no_source(
    manifest: dict[str, Any], sources: list[None]
) -> None:
    assert _sources(manifest) == sources


def _direct_canvases(count: int) -> dict[str, Any]:
    return {"canvases": [{"images": [{"resource": {"@id": PAGE}}]}] * count}


@pytest.mark.parametrize(
    "sequences",
    [
        pytest.param([_direct_canvases(1), _direct_canvases(1)], id="every-sequence"),
        pytest.param(_direct_canvases(2), id="dict-valued"),
        pytest.param(
            ["not-a-sequence", {"canvases": "broken"}, _direct_canvases(2)],
            id="broken-entries-skipped",
        ),
    ],
)
def test_pages_are_read_from_v2_sequences(sequences: Any) -> None:
    assert _sources({"sequences": sequences}) == [DIRECT, DIRECT]


def test_canvases_carry_position_and_label() -> None:
    manifest = {
        "sequences": [
            {
                "canvases": [
                    {"label": "Titelblatt", "images": [{"resource": {"@id": PAGE}}]},
                    {"label": "blank", "images": []},
                    {
                        "label": {"de": ["S. 2"]},
                        "images": [{"resource": {"service": {"@id": BASE}}}],
                    },
                ]
            }
        ]
    }
    assert extract_canvases(manifest) == [
        Canvas(1, DIRECT, "Titelblatt"),
        Canvas(2, None, "blank"),
        Canvas(3, SERVICE, "S. 2"),
    ]


class TestExtractManifestMetadata:
    def test_v2_manifest(self) -> None:
        manifest = {
            "label": "Le Viandier de Taillevent",
            "attribution": "BnF Gallica",
            "metadata": [
                {"label": "Title", "value": "Le Viandier"},
                {"label": "Author", "value": "Taillevent"},
                {"label": "Date", "value": "1486"},
            ],
        }
        meta = extract_manifest_metadata(manifest)
        assert meta.label == "Le Viandier de Taillevent"
        assert meta.attribution == "BnF Gallica"
        assert meta.metadata["Title"] == "Le Viandier"
        assert meta.metadata["Author"] == "Taillevent"
        assert meta.metadata["Date"] == "1486"

    def test_v3_manifest_language_map(self) -> None:
        manifest = {
            "label": {"en": ["The Cookbook"], "de": ["Das Kochbuch"]},
            "requiredStatement": {"value": {"en": ["Public Domain"]}},
            "metadata": [
                {"label": {"en": ["Creator"]}, "value": {"en": ["Anonymous"]}},
            ],
        }
        meta = extract_manifest_metadata(manifest)
        assert meta.label == "The Cookbook"
        assert meta.attribution == "Public Domain"
        assert meta.metadata["Creator"] == "Anonymous"

    def test_empty_manifest(self) -> None:
        meta = extract_manifest_metadata({})
        assert meta.label is None
        assert meta.attribution is None
        assert dict(meta.metadata) == {}

    def test_list_label_fallback(self) -> None:
        meta = extract_manifest_metadata({"label": ["Some Title"]})
        assert meta.label == "Some Title"
