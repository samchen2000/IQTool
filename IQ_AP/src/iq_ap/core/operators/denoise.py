"""Denoising operator supporting Gaussian, Bilateral, and Fast Non-Local Means."""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np

from iq_ap.core.image_buffer import ImageBuffer
from iq_ap.core.operator_base import ImageOperator, ParamSpec


class DenoiseOperator(ImageOperator):
    """Spatial denoising operator with selectable filter algorithms.

    - `method == "none"` or `strength == 0.0` is exact identity.
    - `gaussian`: Gaussian blur with sigma scaled by `strength`.
    - `bilateral`: Edge-preserving bilateral filter in float32.
    - `nlm`: OpenCV fastNlMeansDenoisingColored (encapsulated uint8 boundary).
    """

    op_id = "denoise"
    display_name = "降噪 (Denoising)"
    category = "Detail"
    supports_linear_rgb = False

    def param_specs(self) -> list[ParamSpec]:
        return [
            ParamSpec(
                name="method",
                label="演算法",
                param_type="choice",
                default="bilateral",
                choices=("none", "gaussian", "bilateral", "nlm"),
            ),
            ParamSpec(
                name="strength",
                label="強度 (Strength)",
                param_type="float",
                default=0.0,
                min_val=0.0,
                max_val=10.0,
                step=0.1,
            ),
            ParamSpec(
                name="sigma_color",
                label="色彩門檻 (Bilateral)",
                param_type="float",
                default=0.08,
                min_val=0.01,
                max_val=0.5,
                step=0.01,
            ),
        ]

    def apply(self, image: ImageBuffer, params: dict[str, Any]) -> ImageBuffer:
        p = self.sanitize_params(params)
        method = str(p["method"])
        strength = float(p["strength"])
        sigma_color = float(p["sigma_color"])

        if method == "none" or strength <= 0.0:
            return image.clone()

        src = np.clip(image.data, 0.0, 1.0).astype(np.float32)

        if method == "gaussian":
            sigma = max(0.1, strength * 0.5)
            out = cv2.GaussianBlur(
                src, ksize=(0, 0), sigmaX=sigma, sigmaY=sigma, borderType=cv2.BORDER_REFLECT101
            )
            return image.clone(data=out)

        if method == "bilateral":
            d = max(3, int(round(strength * 2.0)) | 1)
            d = min(d, 15)
            sigma_space = max(1.0, strength * 2.0)
            out = cv2.bilateralFilter(src, d=d, sigmaColor=sigma_color, sigmaSpace=sigma_space)
            return image.clone(data=out)

        if method == "nlm":
            h_param = float(strength * 2.5)
            if image.color_space == "GRAY":
                u8 = np.rint(src * 255.0).astype(np.uint8)
                denoised_u8 = cv2.fastNlMeansDenoising(u8, None, h_param, 7, 21)
                out = denoised_u8.astype(np.float32) / 255.0
            else:
                u8_rgb = np.rint(src * 255.0).astype(np.uint8)
                u8_bgr = cv2.cvtColor(u8_rgb, cv2.COLOR_RGB2BGR)
                denoised_bgr = cv2.fastNlMeansDenoisingColored(
                    u8_bgr, None, h_param, h_param, 7, 21
                )
                denoised_rgb = cv2.cvtColor(denoised_bgr, cv2.COLOR_BGR2RGB)
                out = denoised_rgb.astype(np.float32) / 255.0
            return image.clone(data=out)

        return image.clone()
