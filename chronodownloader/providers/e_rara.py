"""e-rara.ch: digitized rare books of Swiss libraries.

Search and downloads are those of
:class:`~chronodownloader.providers._visual_library.VisualLibrary`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from ._visual_library import VisualLibrary
from .base import Provider

if TYPE_CHECKING:
    from chronodownloader.settings import Settings

__all__ = ["ERara", "build"]


class ERara(VisualLibrary):
    """The e-rara adapter."""

    key: ClassVar[str] = "e_rara"
    site: ClassVar[str] = "https://www.e-rara.ch"
    hosts: ClassVar[frozenset[str]] = frozenset({"e-rara.ch"})


def build(settings: Settings) -> Provider:
    """Return the e-rara adapter; it reads no settings."""
    return ERara()
