"""Lens Distortion correction / simulation operator (Brown-Conrady pinhole model)."""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np

from iq_ap.core.image_buffer import ImageBuffer
from iq_ap.core.operator_base import ImageOperator, ParamSpec


class DistortionOperator(ImageOperator):
    """Apply radial (k1, k2, k3) and tangential (p1, p2) lens distortion remap.

    Coordinate convention:
    - Optical center is placed at `(W/2, H/2)` with focal length `f = max(W, H) * zoom`.
    - Positive/negative `k1..k3` support both pincushion/barrel correction and simulation.
    - Border mode defaults to constant black (`constant`) or `reflect`.
    """

    op_id = "distortion"
    display_name = "畸變調整 (Distortion)"
    category = "Geometry"
    supports_linear_rgb = False

    def param_specs(self) -> list[ParamSpec]:
        return [
            ParamSpec("k1", "徑向係數 k1", "float", 0.0, -1.0, 1.0, 0.01),
            ParamSpec("k2", "徑向係數 k2", "float", 0.0, -1.0, 1.0, 0.01),
            ParamSpec("k3", "徑向係數 k3", "float", 0.0, -1.0, 1.0, 0.01),
            ParamSpec("p1", "切向係數 p1", "float", 0.0, -0.5, 0.5, 0.005),
            ParamSpec("p2", "切向係數 p2", "float", 0.0, -0.5, 0.5, 0.005),
            ParamSpec("zoom", "縮放補償 (Zoom)", "float", 1.0, 0.5, 2.0, 0.02),
            ParamSpec(
                "border_mode",
                "邊界填充模式",
                "choice",
                "constant",
                choices=("constant", "reflect", "replicate"),
            ),
        ]

    def apply(self, image: ImageBuffer, params: dict[str, Any]) -> ImageBuffer:
        p = self.sanitize_params(params)
        k1, k2, k3 = float(p["k1"]), float(p["k2"]), float(p["k3"])
        p1, p2 = float(p["p1"]), float(p["p2"])
        zoom = float(p["zoom"])
        border_choice = str(p["border_mode"])

        if k1 == 0.0 and k2 == 0.0 and k3 == 0.0 and p1 == 0.0 and p2 == 0.0 and zoom == 1.0:
            return image.clone()

        h, w = image.height, image.width
        f = float(max(w, h))
        cx = (w - 1) * 0.5
        cy = (h - 1) * 0.5

        camera_matrix = np.array(
            [[f, 0.0, cx], [0.0, f, cy], [0.0, 0.0, 1.0]],
            dtype=np.float64,
        )
        new_camera_matrix = np.array(
            [[f * zoom, 0.0, cx], [0.0, f * zoom, cy], [0.0, 0.0, 1.0]],
            dtype=np.float64,
        )
        dist_coeffs = np.array([k1, k2, p1, p2, k3], dtype=np.float64)

        map_x, map_y = cv2.initUndistortRectifyMap(
            camera_matrix,
            dist_coeffs,
            None,
            new_camera_matrix,
            (w, h),
            cv2.CV_16SC2,
        )

        border_map = {
            "constant": cv2.BORDER_CONSTANT,
            "reflect": cv2.BORDER_REFLECT101,
            "replicate": cv2.BORDER_REPLICATE,
        }
        out = cv2.remap(
            image.data,
            map_x,
            map_y,
            interpolation=cv2.INTER_LINEAR,
            borderMode=border_map.get(border_choice, cv2.BORDER_CONSTANT),
            borderValue=0.0,
        )
        del map_x, map_y
        return image.clone(data=out)
