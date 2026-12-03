"""Exposure (EV) adjustment operator."""

from __future__ import annotations

from typing import Any

import numpy as np

from iq_ap.core.image_buffer import ImageBuffer
from iq_ap.core.operator_base import ImageOperator, ParamSpec


class ExposureOperator(ImageOperator):
    """Adjust exposure using stops (EV): I_out = I_in * (2 ** ev).

    Supports operating in Linear RGB space when pipeline `linear_color_ops` is enabled.
    """

    op_id = "exposure"
    display_name = "曝光 (Exposure)"
    category = "Tone"
    supports_linear_rgb = True

    def param_specs(self) -> list[ParamSpec]:
        return [
            ParamSpec(
                name="ev",
                label="曝光補償 (EV)",
                param_type="float",
                default=0.0,
                min_val=-4.0,
                max_val=4.0,
                step=0.05,
                description="EV stops: multiplier = 2^ev",
            )
        ]

    def apply(self, image: ImageBuffer, params: dict[str, Any]) -> ImageBuffer:
        p = self.sanitize_params(params)
        ev = float(p["ev"])
        if ev == 0.0:
            return image.clone()
        gain = np.float32(2.0**ev)
        out = image.data * gain
        return image.clone(data=out)
