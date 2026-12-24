"""Visual Library platforms (e-rara, e-manuscripta): SRU search, IIIF downloads.

Ported from ChronoDownloader v1.30.3 ``api/providers/e_rara.py`` on
19.10.2026. Changed: an answer that is not XML raises
:class:`InvalidResponse` instead of yielding no results, and the platform's
site is a class attribute, since both libraries run the same software.
"""

from __future__ import annotations

import logging
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar, Final

from ._query import escape_sru_literal, mods_creator, mods_date, parse_year
from ._urls import on_hosts, path_match
from .base import (
    Capabilities,
    DownloadRequest,
    DownloadResult,
    InvalidResponse,
    ItemNotFound,
    PageRef,
    SearchQuery,
    SearchRecord,
    source_id_of,
)
from .iiif_download import download_manifest, fetch_json, manifest_page_refs

if TYPE_CHECKING:
    from chronodownloader.net import Network

__all__ = ["VisualLibrary", "build_query"]

logger = logging.getLogger(__name__)

_TITLE_PATH = re.compile(r"/(?:content/(?:titleinfo|structure)|i3f/v\d+)/(\d+)")

_NS = {
    "srw": "http://www.loc.gov/zing/srw/",
    "mods": "http://www.loc.gov/mods/v3",
    "vl": "http://visuallibrary.net/vl",
}


def build_query(title: str, creator: str | None) -> str:
    """Return the CQL query: quoted terms joined by ``and``.

    CQL needs an explicit boolean between terms; a bare space is invalid.
    """
    terms = [f'"{escape_sru_literal(term)}"' for term in (title, creator) if term]
    return " and ".join(terms)


def _child_text(parent: ET.Element | None, path: str) -> str | None:
    element = parent.find(path, _NS) if parent is not None else None
    if element is None or not element.text or not element.text.strip():
        return None
    return element.text.strip()


class VisualLibrary:
    """A Visual Library adapter; ``source_id`` is the platform's id (VLID).

    A subclass names its ``key``, its ``site`` (the base URL) and its
    ``hosts``. ``search`` lets :class:`~chronodownloader.net.RequestFailed`,
    :class:`~chronodownloader.net.BreakerOpen` and
    :class:`~chronodownloader.net.QuotaSpent` propagate; ``download`` and
    ``pages`` raise provider errors.
    """

    key: ClassVar[str]
    site: ClassVar[str]
    hosts: ClassVar[frozenset[str]]
    capabilities: Final = Capabilities(iiif=True)

    @property
    def sru_url(self) -> str:
        """The platform's SRU endpoint."""
        return f"{self.site}/sru"

    def _record(self, record: ET.Element) -> SearchRecord | None:
        """Return the record of one SRU entry, or None without MODS or an id."""
        mods = record.find(".//mods:mods", _NS)
        extra = record.find(".//srw:extraRecordData", _NS)
        vlid = _child_text(extra, "vl:id")
        if mods is None or not vlid:
            return None
        prefix = _child_text(extra, "vl:prefix")
        # A top-level name only: ".//mods:name" would also match a subject
        # heading, the person the work is about.
        creator = mods_creator(mods, _NS)
        creators = [part.strip() for part in (creator or "").split(";")]
        date = mods_date(mods, _NS)
        return SearchRecord(
            provider=self.key,
            source_id=vlid,
            title=_child_text(mods, ".//mods:titleInfo/mods:title") or "",
            creators=tuple(part for part in creators if part),
            date=date,
            year=parse_year(date),
            item_url=f"{self.site}/{prefix}/{vlid}" if prefix else None,
            iiif_manifest=self.item_manifest_url(vlid),
        )

    def parse_search(self, content: bytes) -> list[SearchRecord]:
        """Return the records of an SRU answer.

        Raises:
            InvalidResponse: *content* is not XML.
        """
        try:
            root = ET.fromstring(content)
        except ET.ParseError as exc:
            raise InvalidResponse(self.key, self.sru_url, f"not XML: {exc}") from exc
        records = (
            self._record(record) for record in root.findall(".//srw:record", _NS)
        )
        return [record for record in records if record is not None]

    def search(
        self, query: SearchQuery, *, network: Network, limit: int
    ) -> list[SearchRecord]:
        """Return at most *limit* records; an empty query sends nothing."""
        cql = build_query(query.title, query.creator)
        if not cql:
            return []
        logger.info("Searching %s for: %s", self.key, query.title)
        response = network.request(
            self.key,
            "GET",
            self.sru_url,
            params={
                "version": "1.2",
                "operation": "searchRetrieve",
                "query": cql,
                "maximumRecords": str(limit),
                "recordSchema": "mods",
            },
        )
        return self.parse_search(response.content)[:limit]

    def _manifest_url(self, record_or_id: SearchRecord | str) -> tuple[str, str]:
        """Return the item's id and manifest URL; a record's own manifest wins.

        Raises:
            ItemNotFound: The item has neither an id nor a manifest.
        """
        vlid = source_id_of(record_or_id)
        if isinstance(record_or_id, SearchRecord) and record_or_id.iiif_manifest:
            return vlid, record_or_id.iiif_manifest
        if not vlid:
            raise ItemNotFound(self.key, vlid)
        return vlid, self.item_manifest_url(vlid)

    def download(
        self,
        record_or_id: SearchRecord | str,
        *,
        network: Network,
        staging_dir: Path,
        request: DownloadRequest,
    ) -> DownloadResult:
        """Stage the item's manifest, rendering and page images."""
        vlid, url = self._manifest_url(record_or_id)
        manifest = fetch_json(network, self.key, url, slot=request.slot, item=vlid)
        return download_manifest(
            network,
            self.key,
            manifest,
            source_id=vlid,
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
        vlid, url = self._manifest_url(record_or_id)
        manifest = fetch_json(network, self.key, url, item=vlid)
        return manifest_page_refs(manifest, first_n=first_n, max_px=max_px)

    def item_id_from_url(self, url: str) -> str | None:
        """Return the VLID of a title URL or of the IIIF manifest.

        Title URLs read ``/<prefix>/content/titleinfo/<id>`` or
        ``.../structure/<id>``, the manifest ``/i3f/v20/<id>/``. A
        ``pageview`` or ``zoom`` URL names a page, not the title: None.
        """
        if not on_hosts(url, self.hosts):
            return None
        return path_match(url, _TITLE_PATH)

    def item_manifest_url(self, item_id: str) -> str:
        """Return the item's IIIF manifest URL."""
        return f"{self.site}/i3f/v20/{item_id}/manifest"
