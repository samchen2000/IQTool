"""HSV (Hue, Saturation, Value) color adjustment operator."""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np

from iq_ap.core.image_buffer import ImageBuffer
from iq_ap.core.operator_base import ImageOperator, ParamSpec


class HSVOperator(ImageOperator):
    """Adjust Hue, Saturation, and Value in HSV space using 0..255 controls (128 = neutral).

    Parameter mapping (neutral = 128):
    - `hue` (0..255): shifts Hue by `(hue - 128) * (180.0 / 128.0)` degrees modulo 360°.
    - `saturation` (0..255): scales Saturation by `saturation / 128.0`, clamped to [0, 1].
    - `value` (0..255): scales Value by `value / 128.0`, clamped to [0, 1].
    """

    op_id = "hsv"
    display_name = "HSV 色彩調整 (Hue / Sat / Val)"
    category = "Color"
    supports_linear_rgb = False

    def param_specs(self) -> list[ParamSpec]:
        return [
            ParamSpec("hue", "色相 (Hue)", "int", 128, 0, 255, 1),
            ParamSpec("saturation", "飽和度 (Saturation)", "int", 128, 0, 255, 1),
            ParamSpec("value", "明度 (Value)", "int", 128, 0, 255, 1),
        ]

    def apply(self, image: ImageBuffer, params: dict[str, Any]) -> ImageBuffer:
        p = self.sanitize_params(params)
        hue_val = int(p["hue"])
        sat_val = int(p["saturation"])
        val_val = int(p["value"])

        if hue_val == 128 and sat_val == 128 and val_val == 128:
            return image.clone()

        v_scale = np.float32(val_val / 128.0)
        if image.color_space == "GRAY":
            out_gray = np.clip(image.data * v_scale, 0.0, 1.0)
            return image.clone(data=np.ascontiguousarray(out_gray, dtype=np.float32))

        rgb = np.ascontiguousarray(np.clip(image.data, 0.0, 1.0), dtype=np.float32)
        hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)

        if hue_val != 128:
            delta_h = np.float32((hue_val - 128) * (180.0 / 128.0))
            hsv[:, :, 0] = np.mod(hsv[:, :, 0] + delta_h, np.float32(360.0))

        if sat_val != 128:
            s_scale = np.float32(sat_val / 128.0)
            hsv[:, :, 1] = np.clip(hsv[:, :, 1] * s_scale, 0.0, 1.0)

        if val_val != 128:
            hsv[:, :, 2] = np.clip(hsv[:, :, 2] * v_scale, 0.0, 1.0)

        out_rgb = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)
        out_rgb = np.clip(out_rgb, 0.0, 1.0)
        return image.clone(data=np.ascontiguousarray(out_rgb, dtype=np.float32))
