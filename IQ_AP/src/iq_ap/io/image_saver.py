"""Unicode-safe image export preserving 8-bit or 16-bit depth."""

from __future__ import annotations

from pathlib import Path

import cv2

from iq_ap.core.image_buffer import ImageBuffer


def save_image(
    image: ImageBuffer,
    path: str | Path,
    *,
    bit_depth: int | None = None,
    jpeg_quality: int = 95,
) -> Path:
    """Save an ImageBuffer to PNG, JPEG, BMP, or TIFF (Unicode-path safe on Windows)."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    ext = target.suffix.lower() or ".png"

    out_depth = bit_depth if bit_depth is not None else image.bit_depth
    use_16bit = out_depth == 16 and ext in (".png", ".tif", ".tiff")

    if use_16bit:
        rgb = image.to_uint16_rgb()
    else:
        rgb = image.to_uint8_rgb()

    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    params: list[int] = []
    if ext in (".jpg", ".jpeg"):
        params = [cv2.IMWRITE_JPEG_QUALITY, int(max(1, min(100, jpeg_quality)))]

    ok, encoded = cv2.imencode(ext, bgr, params)
    if not ok:
        raise OSError(f"Failed to encode image for format '{ext}': {target}")

    target.write_bytes(encoded.tobytes())
    return target
