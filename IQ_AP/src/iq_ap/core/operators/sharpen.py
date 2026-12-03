"""Unsharp Mask sharpening operator."""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np

from iq_ap.core.image_buffer import ImageBuffer
from iq_ap.core.operator_base import ImageOperator, ParamSpec


class SharpenOperator(ImageOperator):
    """Unsharp Mask sharpening: I_out = I_in + amount * mask * (I_in - blur(I_in)).

    Pixels whose absolute detail magnitude is below `threshold` are not boosted,
    helping suppress flat-region noise amplification.
    """

    op_id = "sharpen"
    display_name = "銳化 (Sharpening)"
    category = "Detail"
    supports_linear_rgb = False

    def param_specs(self) -> list[ParamSpec]:
        return [
            ParamSpec("amount", "強度 (Amount)", "float", 0.0, 0.0, 4.0, 0.05),
            ParamSpec("radius", "半徑 (Sigma)", "float", 1.0, 0.3, 10.0, 0.1),
            ParamSpec("threshold", "閾值 (Threshold)", "float", 0.0, 0.0, 0.2, 0.005),
        ]

    def apply(self, image: ImageBuffer, params: dict[str, Any]) -> ImageBuffer:
        p = self.sanitize_params(params)
        amount = float(p["amount"])
        radius = float(p["radius"])
        threshold = float(p["threshold"])

        if amount == 0.0:
            return image.clone()

        blurred = cv2.GaussianBlur(
            image.data,
            ksize=(0, 0),
            sigmaX=radius,
            sigmaY=radius,
            borderType=cv2.BORDER_REFLECT101,
        )
        detail = image.data - blurred
        if threshold > 0.0:
            mask = (np.abs(detail) >= threshold).astype(np.float32)
            detail = detail * mask

        out = np.clip(image.data + np.float32(amount) * detail, 0.0, 1.0)
        return image.clone(data=out)
