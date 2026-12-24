"""National Library of Norway (nb.no): catalog API search, IIIF downloads.

Search asks the open catalog API (https://api.nb.no/) for books anyone may
read; downloads fetch the item's IIIF Presentation v2 manifest, which carries
a PDF rendering and the page images.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, ClassVar, Final

from ._query import parse_year
from ._urls import on_hosts, path_match
from .base import (
    Capabilities,
    DownloadRequest,
    DownloadResult,
    InvalidResponse,
    ItemNotFound,
    PageRef,
    Provider,
    SearchQuery,
    SearchRecord,
    source_id_of,
)
from .iiif_download import download_manifest, fetch_json, manifest_page_refs

if TYPE_CHECKING:
    import requests

    from chronodownloader.net import Network
    from chronodownloader.settings import Settings

__all__ = ["NbNorway", "build"]

logger = logging.getLogger(__name__)

KEY: Final = "nb_norway"
SEARCH_URL = "https://api.nb.no/catalog/v1/items"
MANIFEST_URL = "https://api.nb.no/catalog/v1/iiif/{urn}/manifest"
ITEM_URL = "https://www.nb.no/items/{urn}"

# An item's URN; a page's URN adds "_0003" and the like.
_URN = re.compile(r"(URN:NBN:no-nb_[a-z]+_\d+)", re.IGNORECASE)


def _mapping(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _record(item: Any) -> SearchRecord | None:
    """Return the record of one search item, or None without a URN."""
    metadata = _mapping(_mapping(item).get("metadata"))
    urn = _mapping(metadata.get("identifiers")).get("urn")
    if not isinstance(urn, str) or not urn:
        return None
    origin = _mapping(metadata.get("originInfo"))
    raw = {
        "place": _mapping(metadata.get("geographic")).get("city"),
        "publisher": origin.get("publisher"),
        "language": ", ".join(
            str(code)
            for entry in metadata.get("languages") or []
            if (code := _mapping(entry).get("code"))
        ),
    }
    date = str(origin["issued"]) if origin.get("issued") else None
    return SearchRecord(
        provider=KEY,
        source_id=urn,
        title=" ".join(str(metadata.get("title") or "").split()),
        creators=tuple(str(name) for name in metadata.get("creators") or [] if name),
        date=date,
        year=parse_year(date),
        place=raw["place"],
        publisher=raw["publisher"],
        language=raw["language"] or None,
        item_url=ITEM_URL.format(urn=urn),
        iiif_manifest=MANIFEST_URL.format(urn=urn),
        raw=MappingProxyType({key: value for key, value in raw.items() if value}),
    )


def parse_search(response: requests.Response) -> list[SearchRecord]:
    """Return the records of a search answer.

    Raises:
        InvalidResponse: The answer is not a JSON object.
    """
    try:
        data = response.json()
    except ValueError as exc:
        raise InvalidResponse(KEY, response.url, "not JSON") from exc
    if not isinstance(data, Mapping):
        raise InvalidResponse(KEY, response.url, "not a JSON object")
    items = _mapping(data.get("_embedded")).get("items") or []
    records = (_record(item) for item in items)
    return [record for record in records if record is not None]


def _manifest_url(record_or_id: SearchRecord | str) -> tuple[str, str]:
    """Return the item's URN and manifest URL.

    Raises:
        ItemNotFound: The item has no URN.
    """
    urn = source_id_of(record_or_id)
    if not urn:
        raise ItemNotFound(KEY, urn)
    return urn, MANIFEST_URL.format(urn=urn)


class NbNorway:
    """The adapter; ``source_id`` is the item's URN.

    ``search`` lets :class:`~chronodownloader.net.RequestFailed`,
    :class:`~chronodownloader.net.BreakerOpen` and
    :class:`~chronodownloader.net.QuotaSpent` propagate; ``download`` and
    ``pages`` raise provider errors.
    """

    key: Final = KEY
    capabilities: Final = Capabilities(iiif=True)
    hosts: ClassVar[frozenset[str]] = frozenset({"nb.no"})

    def search(
        self, query: SearchQuery, *, network: Network, limit: int
    ) -> list[SearchRecord]:
        """Return at most *limit* openly readable books whose metadata match.

        Every word of the title and the creator must match; the full text is
        not searched.
        """
        terms = f"{query.title} {query.creator}" if query.creator else query.title
        logger.info("Searching nb.no for: %s", query.title)
        response = network.request(
            KEY,
            "GET",
            SEARCH_URL,
            params={
                "q": " ".join(re.findall(r"\w+", terms)),
                "size": str(limit),
                "searchType": "FIELD_RESTRICTED_SEARCH",
                "digitalAccessibleOnly": "true",
                "filter": "mediatype:bøker",
            },
        )
        return parse_search(response)[:limit]

    def download(
        self,
        record_or_id: SearchRecord | str,
        *,
        network: Network,
        staging_dir: Path,
        request: DownloadRequest,
    ) -> DownloadResult:
        """Stage the item's manifest, PDF rendering and page images."""
        urn, url = _manifest_url(record_or_id)
        manifest = fetch_json(network, KEY, url, slot=request.slot, item=urn)
        return download_manifest(
            network,
            KEY,
            manifest,
            source_id=urn,
            staging_dir=staging_dir,
            request=request,
            manifest_url=url,
            image_max_px=self.capabilities.image_max_px,
        )

    def pages(
        self,
        record_or_id: SearchRecord | str,
        *,
        network: Network,
        first_n: int,
        max_px: int,
    ) -> list[PageRef]:
        """Return the first *first_n* canvases of the item at *max_px*."""
        urn, url = _manifest_url(record_or_id)
        manifest = fetch_json(network, KEY, url, item=urn)
        return manifest_page_refs(manifest, first_n=first_n, max_px=max_px)

    def item_id_from_url(self, url: str) -> str | None:
        """Return the URN in an item, viewer or manifest URL, or None."""
        if not on_hosts(url, self.hosts):
            return None
        return path_match(url, _URN)

    def item_manifest_url(self, item_id: str) -> str:
        """Return the item's IIIF manifest URL."""
        return MANIFEST_URL.format(urn=item_id)


def build(settings: Settings) -> Provider:
    """Return the National Library of Norway adapter; it reads no settings."""
    return NbNorway()
