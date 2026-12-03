"""Extensible image format loaders."""

from iq_ap.io.loaders.base import ImageLoader, LoaderRegistry
from iq_ap.io.loaders.standard_loader import StandardImageLoader


def create_default_loader_registry() -> LoaderRegistry:
    """Create a LoaderRegistry with the MVP StandardImageLoader registered."""
    reg = LoaderRegistry()
    reg.register(StandardImageLoader())
    return reg


__all__ = [
    "ImageLoader",
    "LoaderRegistry",
    "StandardImageLoader",
    "create_default_loader_registry",
]
