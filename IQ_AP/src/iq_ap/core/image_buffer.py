"""Unified ImageBuffer container for the IQ_AP core engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np

ColorSpace = Literal["RGB", "GRAY"]
TransferFunction = Literal["sRGB", "LINEAR"]


@dataclass
class ImageBuffer:
    """Unified image representation passed across operators, pipeline, and metrics.

    Invariants:
    - `data` is a C-contiguous `np.float32` array.
    - For `color_space == "RGB"`, shape is `(H, W, 3)`.
    - For `color_space == "GRAY"`, shape is `(H, W)`.
    - Nominal dynamic range is `[0.0, 1.0]`, though intermediate HDR values may exceed 1.0.
    - `transfer` explicitly tracks whether pixel values are in `"sRGB"` or `"LINEAR"` light space.
    """

    data: np.ndarray
    color_space: ColorSpace = "RGB"
    transfer: TransferFunction = "sRGB"
    bit_depth: int = 8
    source_format: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        arr = np.ascontiguousarray(self.data, dtype=np.float32)
        if not np.all(np.isfinite(arr)):
            arr = np.nan_to_num(arr, nan=0.0, posinf=1.0, neginf=0.0).astype(np.float32)

        if self.color_space == "RGB":
            if arr.ndim == 2:
                arr = np.repeat(arr[:, :, np.newaxis], 3, axis=2)
            elif arr.ndim != 3 or arr.shape[2] != 3:
                raise ValueError(f"RGB ImageBuffer requires shape (H, W, 3), got {arr.shape}")
        elif self.color_space == "GRAY":
            if arr.ndim == 3 and arr.shape[2] == 1:
                arr = arr[:, :, 0]
            elif arr.ndim != 2:
                raise ValueError(f"GRAY ImageBuffer requires shape (H, W), got {arr.shape}")
        else:
            raise ValueError(f"Unsupported color_space: {self.color_space}")

        self.data = np.ascontiguousarray(arr, dtype=np.float32)

    @property
    def height(self) -> int:
        return int(self.data.shape[0])

    @property
    def width(self) -> int:
        return int(self.data.shape[1])

    @property
    def channels(self) -> int:
        return 1 if self.data.ndim == 2 else int(self.data.shape[2])

    @property
    def shape(self) -> tuple[int, ...]:
        return tuple(int(x) for x in self.data.shape)

    def clone(self, data: np.ndarray | None = None, **overrides: Any) -> ImageBuffer:
        """Create a copy of this ImageBuffer without mutating the original."""
        new_data = (
            self.data.copy() if data is None else np.ascontiguousarray(data, dtype=np.float32)
        )
        return ImageBuffer(
            data=new_data,
            color_space=overrides.get("color_space", self.color_space),
            transfer=overrides.get("transfer", self.transfer),
            bit_depth=overrides.get("bit_depth", self.bit_depth),
            source_format=overrides.get("source_format", self.source_format),
            metadata=dict(overrides.get("metadata", self.metadata)),
        )

    def to_uint8_rgb(self) -> np.ndarray:
        """Return a clipped C-contiguous uint8 RGB array suitable for display/export."""
        clipped = np.clip(self.data, 0.0, 1.0)
        u8 = np.rint(clipped * 255.0).astype(np.uint8)
        if u8.ndim == 2:
            u8 = np.repeat(u8[:, :, np.newaxis], 3, axis=2)
        return np.ascontiguousarray(u8)

    def to_uint16_rgb(self) -> np.ndarray:
        """Return a clipped C-contiguous uint16 RGB array suitable for 16-bit export."""
        clipped = np.clip(self.data, 0.0, 1.0)
        u16 = np.rint(clipped * 65535.0).astype(np.uint16)
        if u16.ndim == 2:
            u16 = np.repeat(u16[:, :, np.newaxis], 3, axis=2)
        return np.ascontiguousarray(u16)
