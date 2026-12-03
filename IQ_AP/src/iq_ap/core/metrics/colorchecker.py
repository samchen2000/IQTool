"""ColorChecker 24-patch color accuracy metric supporting per-patch ROI overrides."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

import numpy as np

from iq_ap.core.color_space import delta_e_76, delta_e_2000, srgb_to_lab
from iq_ap.core.image_buffer import ImageBuffer
from iq_ap.core.metrics.base import IQMetric, MetricResult
from iq_ap.core.roi import ColorCheckerROI
from iq_ap.utils.paths import resource_path


@lru_cache(maxsize=1)
def load_colorchecker_reference() -> list[dict[str, Any]]:
    """Load standard 24-patch D65 sRGB ColorChecker reference table."""
    ref_file = resource_path("colorchecker_srgb_ref.json")
    with ref_file.open("r", encoding="utf-8") as f:
        payload = json.load(f)
    return list(payload["patches"])


class ColorCheckerMetric(IQMetric):
    """Evaluate 24-patch ColorChecker accuracy using manual 4-corner + per-patch PatchROIs."""

    metric_id = "colorchecker"
    display_name = "ColorChecker 24 色卡分析"
    requires_reference = False

    def compute(
        self,
        image: ImageBuffer,
        reference: ImageBuffer | None = None,
        roi: Any = None,
        options: dict[str, Any] | None = None,
    ) -> MetricResult:
        if image.color_space == "GRAY":
            raise ValueError("ColorChecker analysis requires an RGB image.")

        cc_roi: ColorCheckerROI
        if isinstance(roi, ColorCheckerROI):
            cc_roi = roi
        else:
            cc_roi = ColorCheckerROI.from_image_bounds(image.width, image.height)

        ref_patches = load_colorchecker_reference()
        rgb_img = np.clip(image.data, 0.0, 1.0)

        measured_rgb_list: list[np.ndarray] = []
        ref_rgb_list: list[np.ndarray] = []
        overlays: list[dict[str, Any]] = []

        for patch_roi, ref_info in zip(cc_roi.patches, ref_patches, strict=True):
            rect = patch_roi.to_rect()
            crop = rect.slice_array(rgb_img)
            mean_rgb = np.mean(crop.reshape(-1, 3), axis=0)
            measured_rgb_list.append(mean_rgb)
            ref_rgb_list.append(np.asarray(ref_info["srgb"], dtype=np.float64) / 255.0)
            overlays.append(
                {
                    "type": "patch_rect",
                    "patch_id": patch_roi.patch_id,
                    "name": ref_info["name"],
                    "cx": patch_roi.cx,
                    "cy": patch_roi.cy,
                    "width": patch_roi.width,
                    "height": patch_roi.height,
                    "overridden": patch_roi.overridden,
                }
            )

        meas_rgb = np.stack(measured_rgb_list, axis=0)
        ref_rgb = np.stack(ref_rgb_list, axis=0)

        meas_lab = srgb_to_lab(meas_rgb)
        ref_lab = srgb_to_lab(ref_rgb)

        de2000 = delta_e_2000(meas_lab, ref_lab)
        de76 = delta_e_76(meas_lab, ref_lab)

        meas_chroma = np.sqrt(meas_lab[:, 1] ** 2 + meas_lab[:, 2] ** 2)
        ref_chroma = np.sqrt(ref_lab[:, 1] ** 2 + ref_lab[:, 2] ** 2)

        neutral_mask = np.array([bool(p["is_neutral"]) for p in ref_patches], dtype=bool)
        color_mask = ~neutral_mask

        wb_chroma_err = float(np.mean(meas_chroma[neutral_mask]))
        ref_sat_mean = float(np.mean(ref_chroma[color_mask]))
        meas_sat_mean = float(np.mean(meas_chroma[color_mask]))
        sat_ratio_pct = (meas_sat_mean / max(ref_sat_mean, 1e-6)) * 100.0

        rows: list[dict[str, Any]] = []
        for idx, (patch_roi, ref_info) in enumerate(zip(cc_roi.patches, ref_patches, strict=True)):
            rows.append(
                {
                    "patch_id": patch_roi.patch_id,
                    "name": ref_info["name"],
                    "meas_r": round(float(meas_rgb[idx, 0] * 255.0), 1),
                    "meas_g": round(float(meas_rgb[idx, 1] * 255.0), 1),
                    "meas_b": round(float(meas_rgb[idx, 2] * 255.0), 1),
                    "ref_r": int(ref_info["srgb"][0]),
                    "ref_g": int(ref_info["srgb"][1]),
                    "ref_b": int(ref_info["srgb"][2]),
                    "delta_e_00": round(float(de2000[idx]), 3),
                    "delta_e_76": round(float(de76[idx]), 3),
                    "cx": round(patch_roi.cx, 1),
                    "cy": round(patch_roi.cy, 1),
                    "width": round(patch_roi.width, 1),
                    "height": round(patch_roi.height, 1),
                    "overridden": patch_roi.overridden,
                }
            )

        return MetricResult(
            metric_id=self.metric_id,
            display_name=self.display_name,
            summary={
                "mean_delta_e_00": float(np.mean(de2000)),
                "max_delta_e_00": float(np.max(de2000)),
                "mean_delta_e_76": float(np.mean(de76)),
                "max_delta_e_76": float(np.max(de76)),
                "wb_neutral_chroma_err": wb_chroma_err,
                "saturation_pct": float(sat_ratio_pct),
            },
            tables={"patches": rows},
            overlays=overlays,
            metadata={"corners": list(cc_roi.corners)},
        )
