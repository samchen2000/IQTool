"""Uniformity / Lens Shading Correction (LSC) radial polynomial operator."""

from __future__ import annotations

from typing import Any

import numpy as np

from iq_ap.core.image_buffer import ImageBuffer
from iq_ap.core.operator_base import ImageOperator, ParamSpec


class UniformityOperator(ImageOperator):
    """Radial Lens Shading / Uniformity compensation operator.

    Formula:
        r = normalized radial distance from optical center `(center_x * W, center_y * H)`,
            scaled so `r = 1.0` at the farthest image corner.
        G_luma(r) = max(0.1, 1.0 + c1 * r^2 + c2 * r^4 + c3 * r^6)
        For RGB channels, optional per-channel edge scales (`r_edge`, `g_edge`, `b_edge`)
        apply radial color-shading compensation `1.0 + (ch_edge - 1.0) * r^2`.
    """

    op_id = "uniformity"
    display_name = "均勻性調整 (Uniformity / LSC)"
    category = "Geometry"
    supports_linear_rgb = False

    def param_specs(self) -> list[ParamSpec]:
        return [
            ParamSpec("c1", "徑向增益 c1 (r²)", "float", 0.0, -0.9, 2.0, 0.02),
            ParamSpec("c2", "徑向增益 c2 (r⁴)", "float", 0.0, -0.9, 2.0, 0.02),
            ParamSpec("c3", "徑向增益 c3 (r⁶)", "float", 0.0, -0.9, 2.0, 0.02),
            ParamSpec("r_edge", "R 邊角倍率", "float", 1.0, 0.5, 2.0, 0.01),
            ParamSpec("g_edge", "G 邊角倍率", "float", 1.0, 0.5, 2.0, 0.01),
            ParamSpec("b_edge", "B 邊角倍率", "float", 1.0, 0.5, 2.0, 0.01),
            ParamSpec("center_x", "光學中心 X (0~1)", "float", 0.5, 0.0, 1.0, 0.01),
            ParamSpec("center_y", "光學中心 Y (0~1)", "float", 0.5, 0.0, 1.0, 0.01),
        ]

    def apply(self, image: ImageBuffer, params: dict[str, Any]) -> ImageBuffer:
        p = self.sanitize_params(params)
        c1, c2, c3 = float(p["c1"]), float(p["c2"]), float(p["c3"])
        r_edge, g_edge, b_edge = float(p["r_edge"]), float(p["g_edge"]), float(p["b_edge"])
        cx_rel, cy_rel = float(p["center_x"]), float(p["center_y"])

        if (
            c1 == 0.0
            and c2 == 0.0
            and c3 == 0.0
            and r_edge == 1.0
            and g_edge == 1.0
            and b_edge == 1.0
        ):
            return image.clone()

        h, w = image.height, image.width
        cx = cx_rel * max(1, w - 1)
        cy = cy_rel * max(1, h - 1)

        ys = np.arange(h, dtype=np.float32) - np.float32(cy)
        xs = np.arange(w, dtype=np.float32) - np.float32(cx)
        yy, xx = np.meshgrid(ys, xs, indexing="ij")
        r2_raw = xx * xx + yy * yy

        # Normalize r^2 by the maximum corner distance squared so farthest corner has r = 1.0
        corners_r2 = [
            cx * cx + cy * cy,
            (w - 1 - cx) ** 2 + cy * cy,
            cx * cx + (h - 1 - cy) ** 2,
            (w - 1 - cx) ** 2 + (h - 1 - cy) ** 2,
        ]
        max_r2 = max(1.0, max(corners_r2))
        r2 = r2_raw / np.float32(max_r2)
        r4 = r2 * r2
        r6 = r4 * r2

        luma_gain = np.maximum(
            np.float32(0.05),
            np.float32(1.0) + np.float32(c1) * r2 + np.float32(c2) * r4 + np.float32(c3) * r6,
        )

        if image.color_space == "GRAY":
            out = image.data * luma_gain
            return image.clone(data=out)

        ch_edges = np.array([r_edge - 1.0, g_edge - 1.0, b_edge - 1.0], dtype=np.float32)
        color_gain = np.maximum(
            np.float32(0.05),
            np.float32(1.0) + r2[:, :, np.newaxis] * ch_edges.reshape((1, 1, 3)),
        )
        total_gain = luma_gain[:, :, np.newaxis] * color_gain
        out = image.data * total_gain
        return image.clone(data=out)
