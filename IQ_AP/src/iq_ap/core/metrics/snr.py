"""ColorChecker Row 4 (#19-#24) Pixel SNR metric (R-SNR, G-SNR, B-SNR, Y-SNR in dB)."""

from __future__ import annotations

from typing import Any

import numpy as np

from iq_ap.core.color_space import rgb_to_luma
from iq_ap.core.image_buffer import ImageBuffer
from iq_ap.core.metrics.base import IQMetric, MetricResult
from iq_ap.core.roi import SNRROI

_GRAY_PATCH_NAMES: tuple[str, ...] = (
    "White 9.5",
    "Neutral 8",
    "Neutral 6.5",
    "Neutral 5",
    "Neutral 3.5",
    "Black 2",
)


def _safe_snr_db(signal: float, noise: float, *, max_db: float = 100.0) -> float:
    """Compute 20 * log10(signal / noise) in dB with numerical safety against zero/NaN/Inf."""
    if not np.isfinite(signal) or not np.isfinite(noise) or signal <= 1e-12:
        return 0.0
    if noise <= 1e-12:
        return float(max_db)
    val = 20.0 * float(np.log10(signal / noise))
    return float(np.clip(val, -20.0, max_db))


class SNRMetric(IQMetric):
    """Evaluate R, G, B, Y pixel SNR (dB) across ColorChecker patches #19-#24 (Zones 1-6).

    Formulas:
    - Per-patch Pixel SNR (dB): `20 * log10(mean(S_i) / std(N_i))` for each channel R, G, B, Y.
    - `SNR_BW` (dB): `20 * log10((S_white - S_black) / N_midgray)` using Zone 1 (#19 White),
      Zone 4 (#22 Neutral 5 middle gray), and Zone 6 (#24 Black).
    """

    metric_id = "snr"
    display_name = "SNR (ColorChecker #19~#24)"
    requires_reference = False

    def compute(
        self,
        image: ImageBuffer,
        reference: ImageBuffer | None = None,
        roi: Any = None,
        options: dict[str, Any] | None = None,
    ) -> MetricResult:
        snr_roi = (
            roi
            if isinstance(roi, SNRROI)
            else SNRROI.from_image_bounds(image.width, image.height)
        )
        clipped = np.clip(image.data, 0.0, 1.0).astype(np.float64, copy=False)
        luma = rgb_to_luma(clipped).astype(np.float64, copy=False)

        zones: list[int] = []
        r_snrs: list[float] = []
        g_snrs: list[float] = []
        b_snrs: list[float] = []
        y_snrs: list[float] = []

        means: dict[str, list[float]] = {"R": [], "G": [], "B": [], "Y": []}
        stds: dict[str, list[float]] = {"R": [], "G": [], "B": [], "Y": []}

        table_rows: list[dict[str, Any]] = []
        overlays: list[dict[str, Any]] = []
        total_pixels = 0

        for idx, patch in enumerate(snr_roi.patches):
            zone_num = idx + 1
            rect = patch.to_rect()
            x0, y0, x1, y1 = rect.clamp_bounds(image.width, image.height)

            y_crop = luma[y0:y1, x0:x1]
            n_px = int(y_crop.size)
            total_pixels += n_px
            ddof = 1 if n_px > 1 else 0

            if clipped.ndim == 3 and clipped.shape[2] == 3:
                rgb_crop = clipped[y0:y1, x0:x1, :]
                r_vals = rgb_crop[:, :, 0]
                g_vals = rgb_crop[:, :, 1]
                b_vals = rgb_crop[:, :, 2]
            else:
                r_vals = g_vals = b_vals = y_crop

            ch_stats: dict[str, tuple[float, float, float]] = {}
            for ch_name, arr in (("R", r_vals), ("G", g_vals), ("B", b_vals), ("Y", y_crop)):
                m = float(np.mean(arr)) if n_px > 0 else 0.0
                s = float(np.std(arr, ddof=ddof)) if n_px > 0 else 0.0
                snr_db = _safe_snr_db(m, s)
                means[ch_name].append(m)
                stds[ch_name].append(s)
                ch_stats[ch_name] = (m, s, snr_db)

            zones.append(zone_num)
            r_snrs.append(ch_stats["R"][2])
            g_snrs.append(ch_stats["G"][2])
            b_snrs.append(ch_stats["B"][2])
            y_snrs.append(ch_stats["Y"][2])

            patch_name = _GRAY_PATCH_NAMES[idx] if idx < len(_GRAY_PATCH_NAMES) else f"#{patch.patch_id}"
            table_rows.append(
                {
                    "zone": zone_num,
                    "patch_id": patch.patch_id,
                    "name": patch_name,
                    "pixels": n_px,
                    "r_snr_db": round(ch_stats["R"][2], 2),
                    "g_snr_db": round(ch_stats["G"][2], 2),
                    "b_snr_db": round(ch_stats["B"][2], 2),
                    "y_snr_db": round(ch_stats["Y"][2], 2),
                    "y_mean": round(ch_stats["Y"][0], 4),
                    "y_std": round(ch_stats["Y"][1], 5),
                    "overridden": patch.overridden,
                }
            )
            overlays.append(
                {
                    "type": "snr_patch",
                    "zone": zone_num,
                    "patch_id": patch.patch_id,
                    "cx": patch.cx,
                    "cy": patch.cy,
                    "width": patch.width,
                    "height": patch.height,
                    "overridden": patch.overridden,
                }
            )

        # SNR_BW (dB) = 20 * log10((S_white - S_black) / N_midgray)
        # Zone 1 (#19) is index 0, Zone 4 (#22 middle gray) is index 3, Zone 6 (#24) is index 5
        snr_bw: dict[str, float] = {}
        for ch_name in ("R", "G", "B", "Y"):
            s_diff = max(0.0, means[ch_name][0] - means[ch_name][5])
            n_mid = stds[ch_name][3]
            snr_bw[ch_name] = _safe_snr_db(s_diff, n_mid)

        return MetricResult(
            metric_id=self.metric_id,
            display_name=self.display_name,
            summary={
                "snr_bw_r_db": snr_bw["R"],
                "snr_bw_g_db": snr_bw["G"],
                "snr_bw_b_db": snr_bw["B"],
                "snr_bw_y_db": snr_bw["Y"],
                "mean_r_snr_db": float(np.mean(r_snrs)),
                "mean_g_snr_db": float(np.mean(g_snrs)),
                "mean_b_snr_db": float(np.mean(b_snrs)),
                "mean_y_snr_db": float(np.mean(y_snrs)),
                "total_pixels": float(total_pixels),
            },
            tables={"patches": table_rows},
            curves={
                "r_snr": (zones, r_snrs),
                "g_snr": (zones, g_snrs),
                "b_snr": (zones, b_snrs),
                "y_snr": (zones, y_snrs),
            },
            overlays=overlays,
            metadata={"total_pixels": total_pixels},
        )
