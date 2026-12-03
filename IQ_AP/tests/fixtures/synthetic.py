"""Synthetic test image generators for deterministic IQ unit and integration testing."""

from __future__ import annotations

import cv2
import numpy as np

from iq_ap.core.image_buffer import ImageBuffer
from iq_ap.core.metrics.colorchecker import load_colorchecker_reference
from iq_ap.core.roi import ColorCheckerROI


def make_gradient_rgb(width: int = 128, height: int = 96) -> ImageBuffer:
    """Create a smooth RGB gradient image in [0.05, 0.95]."""
    xs = np.linspace(0.05, 0.95, width, dtype=np.float32)
    ys = np.linspace(0.05, 0.95, height, dtype=np.float32)
    xx, yy = np.meshgrid(xs, ys)
    r = xx
    g = yy
    b = 0.5 * (1.0 - xx) + 0.5 * yy
    rgb = np.stack([r, g, b], axis=-1)
    return ImageBuffer(data=rgb, color_space="RGB", transfer="sRGB")


def make_checkerboard(width: int = 128, height: int = 128, tile: int = 16) -> ImageBuffer:
    """Create a high-contrast RGB checkerboard image."""
    ys = (np.arange(height) // tile) % 2
    xs = (np.arange(width) // tile) % 2
    board = ((ys[:, None] + xs[None, :]) % 2).astype(np.float32)
    board = 0.1 + 0.8 * board
    rgb = np.repeat(board[:, :, None], 3, axis=2)
    return ImageBuffer(data=rgb, color_space="RGB", transfer="sRGB")


def make_slanted_edge(
    width: int = 200,
    height: int = 200,
    angle_deg: float = 5.0,
    blur_sigma: float = 0.8,
) -> ImageBuffer:
    """Create a synthetic slanted black-to-white edge image for MTF (SFR) testing."""
    yy, xx = np.meshgrid(
        np.arange(height, dtype=np.float32),
        np.arange(width, dtype=np.float32),
        indexing="ij",
    )
    slope = float(np.tan(np.radians(angle_deg)))
    edge_x = (width * 0.5) + slope * (yy - height * 0.5)
    # Soft anti-aliased edge transition
    img = np.where(xx >= edge_x, 0.9, 0.1).astype(np.float32)
    if blur_sigma > 0.0:
        img = cv2.GaussianBlur(img, (0, 0), sigmaX=blur_sigma, sigmaY=blur_sigma)
    rgb = np.repeat(img[:, :, None], 3, axis=2)
    return ImageBuffer(data=rgb, color_space="RGB", transfer="sRGB")


def make_colorchecker_chart(
    width: int = 360,
    height: int = 240,
    margin: int = 30,
) -> tuple[ImageBuffer, ColorCheckerROI]:
    """Create an ideal 24-patch ColorChecker image matching the D65 sRGB reference."""
    canvas = np.full((height, width, 3), 0.15, dtype=np.float32)
    ref_patches = load_colorchecker_reference()

    x0, y0 = margin, margin
    x1, y1 = width - margin, height - margin
    cell_w = (x1 - x0) / 6.0
    cell_h = (y1 - y0) / 4.0

    for idx, ref in enumerate(ref_patches):
        row, col = divmod(idx, 6)
        px0 = int(round(x0 + col * cell_w + 3))
        px1 = int(round(x0 + (col + 1) * cell_w - 3))
        py0 = int(round(y0 + row * cell_h + 3))
        py1 = int(round(y0 + (row + 1) * cell_h - 3))
        color = np.asarray(ref["srgb"], dtype=np.float32) / 255.0
        canvas[py0:py1, px0:px1, :] = color

    roi = ColorCheckerROI(
        corners=[
            (float(x0), float(y0)),
            (float(x1), float(y0)),
            (float(x1), float(y1)),
            (float(x0), float(y1)),
        ],
        default_patch_scale=0.5,
    )
    return ImageBuffer(data=canvas, color_space="RGB", transfer="sRGB"), roi


def make_vignetted_image(
    width: int = 200,
    height: int = 200,
    center_val: float = 0.8,
    falloff: float = 0.4,
) -> ImageBuffer:
    """Create a radially vignetted flat field: Y(r) = center_val * (1 - falloff * r^2)."""
    cy, cx = (height - 1) * 0.5, (width - 1) * 0.5
    ys = np.arange(height, dtype=np.float32) - cy
    xs = np.arange(width, dtype=np.float32) - cx
    yy, xx = np.meshgrid(ys, xs, indexing="ij")
    r2 = (xx * xx + yy * yy) / max(1.0, cx * cx + cy * cy)
    field = np.clip(center_val * (1.0 - falloff * r2), 0.0, 1.0).astype(np.float32)
    rgb = np.repeat(field[:, :, None], 3, axis=2)
    return ImageBuffer(data=rgb, color_space="RGB", transfer="sRGB")
