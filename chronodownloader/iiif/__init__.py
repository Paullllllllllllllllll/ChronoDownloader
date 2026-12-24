"""IIIF support: manifests, canvases, renderings and Image API sizing.

Pure functions over fetched JSON: nothing here sends a request or keeps
state. The provider layer fetches manifests and ``info.json`` documents
through the run's network client and stages the files
(:mod:`chronodownloader.providers.iiif_download`).
"""

from __future__ import annotations

from .image_api import SPECULATIVE_CANDIDATES, image_url_candidates, info_url
from .manifest import (
    Canvas,
    ManifestMetadata,
    PageSource,
    extract_canvases,
    extract_manifest_metadata,
    localized_text,
)
from .renderings import (
    DEFAULT_WHITELIST,
    MAX_RENDERING_ATTEMPTS,
    Rendering,
    collect_all_renderings,
    select_renderings,
)
from .urls import (
    IIIF_MANIFEST_PATTERNS,
    extract_item_id_from_url,
    is_iiif_manifest_url,
)

__all__ = [
    "DEFAULT_WHITELIST",
    "IIIF_MANIFEST_PATTERNS",
    "MAX_RENDERING_ATTEMPTS",
    "SPECULATIVE_CANDIDATES",
    "Canvas",
    "ManifestMetadata",
    "PageSource",
    "Rendering",
    "collect_all_renderings",
    "extract_canvases",
    "extract_item_id_from_url",
    "extract_manifest_metadata",
    "image_url_candidates",
    "info_url",
    "is_iiif_manifest_url",
    "localized_text",
    "select_renderings",
]
