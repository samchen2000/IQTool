"""5-zone (Center + 4 Corners) Uniformity metric reporting Corner/Center and Min/Center."""

from __future__ import annotations

from typing import Any

import numpy as np

from iq_ap.core.color_space import rgb_to_luma
from iq_ap.core.image_buffer import ImageBuffer
from iq_ap.core.metrics.base import IQMetric, MetricResult
from iq_ap.core.roi import UniformityROI


class UniformityMetric(IQMetric):
    """Evaluate 5-zone luminance & color uniformity (Center + TL/TR/BL/BR).

    Summary explicitly includes BOTH:
    - `corner_to_center_avg_pct` and each individual `corner_<zone>_to_center_pct` (`Corner/Center`)
    - `min_to_center_pct` (`Min/Center`)
    """

    metric_id = "uniformity"
    display_name = "Uniformity 5 區均勻性"
    requires_reference = False

    def compute(
        self,
        image: ImageBuffer,
        reference: ImageBuffer | None = None,
        roi: Any = None,
        options: dict[str, Any] | None = None,
    ) -> MetricResult:
        u_roi = roi if isinstance(roi, UniformityROI) else UniformityROI()
        zones = u_roi.build_zones(image.width, image.height)

        clipped = np.clip(image.data, 0.0, 1.0)
        luma = rgb_to_luma(clipped)

        zone_stats: dict[str, dict[str, float]] = {}
        overlays: list[dict[str, Any]] = []

        for zone in zones:
            x0, y0, x1, y1 = zone.rect.clamp_bounds(image.width, image.height)
            y_crop = luma[y0:y1, x0:x1]
            y_mean = float(np.mean(y_crop))

            if clipped.ndim == 3 and clipped.shape[2] == 3:
                rgb_crop = clipped[y0:y1, x0:x1, :]
                r_mean = float(np.mean(rgb_crop[:, :, 0]))
                g_mean = float(np.mean(rgb_crop[:, :, 1]))
                b_mean = float(np.mean(rgb_crop[:, :, 2]))
            else:
                r_mean = g_mean = b_mean = y_mean

            rg_ratio = r_mean / max(g_mean, 1e-6)
            bg_ratio = b_mean / max(g_mean, 1e-6)

            zone_stats[zone.name] = {
                "luma": y_mean,
                "r": r_mean,
                "g": g_mean,
                "b": b_mean,
                "rg_ratio": rg_ratio,
                "bg_ratio": bg_ratio,
            }
            overlays.append(
                {
                    "type": "uniformity_zone",
                    "name": zone.name,
                    "x": float(x0),
                    "y": float(y0),
                    "width": float(x1 - x0),
                    "height": float(y1 - y0),
                }
            )

        center_luma = max(zone_stats["Center"]["luma"], 1e-6)
        center_rg = max(zone_stats["Center"]["rg_ratio"], 1e-6)
        center_bg = max(zone_stats["Center"]["bg_ratio"], 1e-6)

        corner_names = ("TopLeft", "TopRight", "BottomLeft", "BottomRight")
        corner_ratios: dict[str, float] = {}
        for name in corner_names:
            corner_ratios[name] = (zone_stats[name]["luma"] / center_luma) * 100.0

        corner_avg_pct = float(np.mean(list(corner_ratios.values())))
        all_lumas = [zone_stats[z.name]["luma"] for z in zones]
        min_to_center_pct = (float(np.min(all_lumas)) / center_luma) * 100.0

        table_rows: list[dict[str, Any]] = []
        max_rg_shift_pct = 0.0
        max_bg_shift_pct = 0.0
        for zone in zones:
            st = zone_stats[zone.name]
            luma_ratio_pct = (st["luma"] / center_luma) * 100.0
            rg_shift_pct = ((st["rg_ratio"] / center_rg) - 1.0) * 100.0
            bg_shift_pct = ((st["bg_ratio"] / center_bg) - 1.0) * 100.0
            max_rg_shift_pct = max(max_rg_shift_pct, abs(rg_shift_pct))
            max_bg_shift_pct = max(max_bg_shift_pct, abs(bg_shift_pct))
            table_rows.append(
                {
                    "zone": zone.name,
                    "luma": round(st["luma"], 4),
                    "ratio_to_center_pct": round(luma_ratio_pct, 2),
                    "rg_ratio": round(st["rg_ratio"], 4),
                    "bg_ratio": round(st["bg_ratio"], 4),
                    "rg_shift_pct": round(rg_shift_pct, 2),
                    "bg_shift_pct": round(bg_shift_pct, 2),
                }
            )

        return MetricResult(
            metric_id=self.metric_id,
            display_name=self.display_name,
            summary={
                "corner_to_center_avg_pct": corner_avg_pct,
                "min_to_center_pct": min_to_center_pct,
                "corner_tl_to_center_pct": corner_ratios["TopLeft"],
                "corner_tr_to_center_pct": corner_ratios["TopRight"],
                "corner_bl_to_center_pct": corner_ratios["BottomLeft"],
                "corner_br_to_center_pct": corner_ratios["BottomRight"],
                "max_rg_shift_pct": float(max_rg_shift_pct),
                "max_bg_shift_pct": float(max_bg_shift_pct),
            },
            tables={"zones": table_rows},
            overlays=overlays,
            metadata={"box_ratio": u_roi.box_ratio, "margin_ratio": u_roi.margin_ratio},
        )
