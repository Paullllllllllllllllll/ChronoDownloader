"""The National Library of Norway adapter: catalog search and IIIF downloads."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from chronodownloader.net import Network
from chronodownloader.providers.base import (
    DownloadRequest,
    InvalidResponse,
    SearchQuery,
)
from chronodownloader.providers.nb_norway import MANIFEST_URL, SEARCH_URL, NbNorway
from tests.iiif.support import json_reply, pdf, v2_manifest
from tests.net.support import ScriptedServer

from .routing import (
    body_reply,
    fixture_bytes,
    local_path,
    query_of,
    routed_network,
    slot_of,
)

SEARCH = local_path(SEARCH_URL)
URN = "URN:NBN:no-nb_digibok_2013071508197"


@pytest.fixture
def network(server: ScriptedServer) -> Iterator[Network]:
    with routed_network(server) as client:
        yield client


def test_the_recorded_search_parses(server: ScriptedServer, network: Network) -> None:
    server.script(
        SEARCH,
        body_reply(
            fixture_bytes("nb_norway", "search_kogebog.json"), "application/json"
        ),
    )
    first, _second = NbNorway().search(
        SearchQuery("Kogebog: I", creator="Erken"), network=network, limit=2
    )
    assert query_of(server, SEARCH) == {
        "q": ["Kogebog I Erken"],
        "size": ["2"],
        "searchType": ["FIELD_RESTRICTED_SEARCH"],
        "digitalAccessibleOnly": ["true"],
        "filter": ["mediatype:bøker"],
    }
    assert (first.source_id, first.title, first.year) == (URN, "Kogebog I", 1903)
    assert first.creators == ("Erken, Henriette Schønberg",)
    assert (first.place, first.publisher) == ("Kristiania", "Aschehoug")
    assert first.iiif_manifest == MANIFEST_URL.format(urn=URN)


def test_no_hits_and_an_unreadable_answer_differ(
    server: ScriptedServer, network: Network
) -> None:
    server.script(SEARCH, json_reply({"page": {"totalElements": 0}}))
    assert NbNorway().search(SearchQuery("x"), network=network, limit=2) == []
    server.script(SEARCH, body_reply(b"<html>", "text/html"))
    with pytest.raises(InvalidResponse):
        NbNorway().search(SearchQuery("y"), network=network, limit=2)


def test_the_pdf_rendering_completes_the_item(
    server: ScriptedServer, network: Network, tmp_path: Path
) -> None:
    rendering = {"@id": "https://api.nb.no/generate/1", "format": "application/pdf"}
    server.script(
        local_path(MANIFEST_URL.format(urn=URN)),
        json_reply(v2_manifest(rendering=rendering)),
    )
    server.script("/api.nb.no/generate/1", pdf())
    result = NbNorway().download(
        URN,
        network=network,
        staging_dir=tmp_path,
        request=DownloadRequest(slot_of("nb_norway"), format="pdf"),
    )
    assert result.complete
    assert (tmp_path / "rendering.pdf").is_file()
