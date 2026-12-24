"""e-manuscripta.ch: digitized manuscripts of Swiss libraries and archives.

Search and downloads are those of
:class:`~chronodownloader.providers._visual_library.VisualLibrary`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from ._visual_library import VisualLibrary
from .base import Provider

if TYPE_CHECKING:
    from chronodownloader.settings import Settings

__all__ = ["EManuscripta", "build"]


class EManuscripta(VisualLibrary):
    """The e-manuscripta adapter."""

    key: ClassVar[str] = "e_manuscripta"
    site: ClassVar[str] = "https://www.e-manuscripta.ch"
    hosts: ClassVar[frozenset[str]] = frozenset({"e-manuscripta.ch"})


def build(settings: Settings) -> Provider:
    """Return the e-manuscripta adapter; it reads no settings."""
    return EManuscripta()
