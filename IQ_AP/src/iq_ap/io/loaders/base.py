"""Abstract ImageLoader and LoaderRegistry for extensible format support."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from iq_ap.core.image_buffer import ImageBuffer


class ImageLoader(ABC):
    """Base interface for image format decoders (MVP standard formats -> future RAW/YUV)."""

    loader_id: str = ""
    supported_extensions: tuple[str, ...] = ()

    def can_load(self, path: Path) -> bool:
        return path.suffix.lower() in self.supported_extensions

    @abstractmethod
    def load(self, path: Path, options: dict[str, Any] | None = None) -> ImageBuffer:
        """Decode `path` into an sRGB float32 ImageBuffer."""


class LoaderRegistry:
    """Dispatches image loading to registered ImageLoaders without hardcoded UI branches."""

    def __init__(self) -> None:
        self._loaders: list[ImageLoader] = []

    def register(self, loader: ImageLoader) -> None:
        self._loaders.append(loader)

    def supported_extensions(self) -> tuple[str, ...]:
        exts: list[str] = []
        for loader in self._loaders:
            for ext in loader.supported_extensions:
                if ext not in exts:
                    exts.append(ext)
        return tuple(exts)

    def file_dialog_filter(self) -> str:
        """Build a Qt QFileDialog filter string from all registered loaders."""
        patterns = " ".join(f"*{ext}" for ext in self.supported_extensions())
        return f"Images ({patterns});;All Files (*)"

    def load(self, path: str | Path, options: dict[str, Any] | None = None) -> ImageBuffer:
        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(f"Image file not found: {p}")
        for loader in self._loaders:
            if loader.can_load(p):
                return loader.load(p, options=options)
        raise ValueError(f"Unsupported image format: '{p.suffix}' ({p.name})")
