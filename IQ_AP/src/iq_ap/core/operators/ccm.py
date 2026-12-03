"""3x3 Color Correction Matrix (CCM) operator."""

from __future__ import annotations

from typing import Any

import numpy as np

from iq_ap.core.image_buffer import ImageBuffer
from iq_ap.core.operator_base import ImageOperator, ParamSpec

_IDENTITY_3X3 = [
    [1.0, 0.0, 0.0],
    [0.0, 1.0, 0.0],
    [0.0, 0.0, 1.0],
]


class CCMOperator(ImageOperator):
    """Apply a 3x3 Color Correction Matrix: RGB_out = RGB_in @ M^T.

    - Supports Linear RGB execution when pipeline `linear_color_ops` is enabled.
    - When `normalize_rows` is True, each non-zero row is normalized to sum to 1.0
      to preserve neutral white balance.
    - `strength` linearly blends between identity and `matrix` in `[0.0, 1.0]`.
    """

    op_id = "ccm"
    display_name = "色彩矩陣 (CCM 3x3)"
    category = "Color"
    supports_linear_rgb = True

    def param_specs(self) -> list[ParamSpec]:
        return [
            ParamSpec(
                name="matrix",
                label="3x3 色彩校正矩陣",
                param_type="matrix3x3",
                default=_IDENTITY_3X3,
                description="每列對應 [R_out, G_out, B_out] 對 [R_in, G_in, B_in] 的權重",
            ),
            ParamSpec(
                name="normalize_rows",
                label="列歸一化 (維持白點)",
                param_type="bool",
                default=False,
            ),
            ParamSpec(
                name="strength",
                label="套用強度",
                param_type="float",
                default=1.0,
                min_val=0.0,
                max_val=1.0,
                step=0.05,
            ),
        ]

    def apply(self, image: ImageBuffer, params: dict[str, Any]) -> ImageBuffer:
        p = self.sanitize_params(params)
        if image.color_space == "GRAY":
            return image.clone()

        strength = float(p["strength"])
        if strength <= 0.0:
            return image.clone()

        m = np.asarray(p["matrix"], dtype=np.float32)
        if m.shape != (3, 3):
            raise ValueError(f"CCM matrix must have shape (3, 3), got {m.shape}")

        if bool(p["normalize_rows"]):
            row_sums = m.sum(axis=1, keepdims=True)
            safe_sums = np.where(np.abs(row_sums) > 1e-6, row_sums, 1.0)
            m = m / safe_sums

        eye = np.eye(3, dtype=np.float32)
        eff = (1.0 - strength) * eye + strength * m
        if np.allclose(eff, eye, atol=1e-7):
            return image.clone()

        out = np.tensordot(image.data, eff.T, axes=([-1], [0])).astype(np.float32)
        return image.clone(data=out)
