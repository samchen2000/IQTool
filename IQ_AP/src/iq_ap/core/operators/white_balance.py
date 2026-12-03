"""White Balance (per-channel RGB gain) operator."""

from __future__ import annotations

from typing import Any

import numpy as np

from iq_ap.core.image_buffer import ImageBuffer
from iq_ap.core.operator_base import ImageOperator, ParamSpec


class WhiteBalanceOperator(ImageOperator):
    """Per-channel white balance gain: [R, G, B] *= [r_gain, g_gain, b_gain].

    Supports operating in Linear RGB space when pipeline `linear_color_ops` is enabled.
    """

    op_id = "white_balance"
    display_name = "白平衡 (White Balance)"
    category = "Color"
    supports_linear_rgb = True

    def param_specs(self) -> list[ParamSpec]:
        return [
            ParamSpec("r_gain", "R 增益", "float", 1.0, 0.2, 4.0, 0.01),
            ParamSpec("g_gain", "G 增益", "float", 1.0, 0.2, 4.0, 0.01),
            ParamSpec("b_gain", "B 增益", "float", 1.0, 0.2, 4.0, 0.01),
        ]

    def apply(self, image: ImageBuffer, params: dict[str, Any]) -> ImageBuffer:
        p = self.sanitize_params(params)
        rg, gg, bg = float(p["r_gain"]), float(p["g_gain"]), float(p["b_gain"])
        if rg == 1.0 and gg == 1.0 and bg == 1.0:
            return image.clone()
        if image.color_space == "GRAY":
            return image.clone(data=image.data * np.float32(gg))
        gains = np.array([rg, gg, bg], dtype=np.float32).reshape((1, 1, 3))
        out = image.data * gains
        return image.clone(data=out)
