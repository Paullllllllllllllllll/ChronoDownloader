"""Manifest URL recognition and item identifiers."""

from __future__ import annotations

import pytest

from chronodownloader.iiif import extract_item_id_from_url, is_iiif_manifest_url


@pytest.mark.parametrize(
    "url",
    [
        "https://example.org/item/manifest.json",
        "https://example.org/item/manifest",
        "https://gallica.bnf.fr/iiif/ark:/12148/bpt6k1234567",
        "https://babel.hathitrust.org/cgi/imgsrv/manifest/mdp.39015012345678",
        "https://iiif.wellcomecollection.org/presentation/v3/b12345678",
        "https://api.bl.uk/metadata/iiif/ark:/81055/vdc_12345678",
        "https://example.org/iiif/presentation/12345",
    ],
)
def test_manifest_urls_are_recognized(url: str) -> None:
    assert is_iiif_manifest_url(url)


@pytest.mark.parametrize(
    "url",
    [
        "https://archive.org/details/testid",
        "ftp://example.org/manifest.json",
        "",
        None,
        123,
    ],
)
def test_other_values_are_no_manifest_urls(url: object) -> None:
    assert not is_iiif_manifest_url(url)


@pytest.mark.parametrize(
    ("url", "item_id"),
    [
        (
            "https://iiif.archive.org/iiif/collectionofsacr00smit/manifest.json",
            "collectionofsacr00smit",
        ),
        (
            "https://api.digitale-sammlungen.de/iiif/presentation/v2/bsb00001234/manifest",
            "bsb00001234",
        ),
        ("https://example.org/view/abc123/manifest.json", "abc123"),
    ],
)
def test_item_id_is_read_from_the_url(url: str, item_id: str) -> None:
    assert extract_item_id_from_url(url) == item_id


def test_item_id_falls_back_to_a_hash() -> None:
    assert len(extract_item_id_from_url("https://strange.url.org/x")) == 12
