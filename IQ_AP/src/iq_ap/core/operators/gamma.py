"""Gamma correction operator."""

from __future__ import annotations

from typing import Any

import numpy as np

from iq_ap.core.image_buffer import ImageBuffer
from iq_ap.core.operator_base import ImageOperator, ParamSpec


class GammaOperator(ImageOperator):
    """Apply power-law gamma curve: I_out = clip(I_in, 0, 1) ** (1 / gamma).

    - gamma > 1.0 brightens midtones.
    - gamma < 1.0 darkens midtones.
    - gamma == 1.0 is identity.
    """

    op_id = "gamma"
    display_name = "Gamma 校正"
    category = "Tone"
    supports_linear_rgb = False

    def param_specs(self) -> list[ParamSpec]:
        return [
            ParamSpec(
                name="gamma",
                label="Gamma (1/γ 冪次)",
                param_type="float",
                default=1.0,
                min_val=0.2,
                max_val=4.0,
                step=0.05,
                description="gamma > 1.0 提亮中間調，gamma < 1.0 壓暗中間調",
            )
        ]

    def apply(self, image: ImageBuffer, params: dict[str, Any]) -> ImageBuffer:
        p = self.sanitize_params(params)
        gamma = max(1e-4, float(p["gamma"]))
        if gamma == 1.0:
            return image.clone()
        inv_gamma = np.float32(1.0 / gamma)
        clipped = np.clip(image.data, 0.0, 1.0)
        out = np.power(clipped, inv_gamma, dtype=np.float32)
        return image.clone(data=out)
