"""MVP StandardImageLoader for common image formats (PNG, JPEG, BMP, TIFF)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import cv2
import numpy as np

from iq_ap.core.image_buffer import ImageBuffer
from iq_ap.io.loaders.base import ImageLoader


class StandardImageLoader(ImageLoader):
    """Decodes PNG, JPEG, BMP, and TIFF (8-bit and 16-bit) using Unicode-safe byte reading."""

    loader_id = "standard_cv2"
    supported_extensions = (".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff")

    def load(self, path: Path, options: dict[str, Any] | None = None) -> ImageBuffer:
        raw_bytes = np.fromfile(str(path), dtype=np.uint8)
        if raw_bytes.size == 0:
            raise OSError(f"Failed to read bytes from image file: {path}")

        decoded = cv2.imdecode(raw_bytes, cv2.IMREAD_UNCHANGED)
        if decoded is None:
            raise ValueError(f"Failed to decode image file: {path}")

        if decoded.dtype == np.uint16:
            bit_depth = 16
            scale = 65535.0
        elif decoded.dtype == np.uint8:
            bit_depth = 8
            scale = 255.0
        else:
            bit_depth = 16
            scale = float(np.max(decoded)) if float(np.max(decoded)) > 1.0 else 1.0

        arr_f = decoded.astype(np.float32) / np.float32(scale)

        if arr_f.ndim == 2:
            # Convert grayscale to 3-channel RGB for uniform color operator compatibility,
            # while recording original channel count in metadata.
            rgb = np.repeat(arr_f[:, :, np.newaxis], 3, axis=2)
            orig_channels = 1
        elif arr_f.ndim == 3 and arr_f.shape[2] == 4:
            rgb = cv2.cvtColor(arr_f, cv2.COLOR_BGRA2RGB)
            orig_channels = 4
        elif arr_f.ndim == 3 and arr_f.shape[2] == 3:
            rgb = cv2.cvtColor(arr_f, cv2.COLOR_BGR2RGB)
            orig_channels = 3
        else:
            raise ValueError(f"Unsupported channel layout {arr_f.shape} in {path.name}")

        return ImageBuffer(
            data=np.clip(rgb, 0.0, 1.0),
            color_space="RGB",
            transfer="sRGB",
            bit_depth=bit_depth,
            source_format=path.suffix.lower().lstrip("."),
            metadata={
                "path": str(path),
                "filename": path.name,
                "original_channels": orig_channels,
            },
        )
