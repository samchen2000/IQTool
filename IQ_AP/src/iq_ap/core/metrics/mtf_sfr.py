"""Slanted-Edge MTF (SFR) metric with MTF50, MTF30, MTF20 and spatial frequency unit conversion."""

from __future__ import annotations

from typing import Any, Literal

import numpy as np
from scipy.signal import savgol_filter

from iq_ap.core.color_space import rgb_to_luma, srgb_to_linear
from iq_ap.core.image_buffer import ImageBuffer
from iq_ap.core.metrics.base import IQMetric, MetricResult
from iq_ap.core.roi import MultiSFRROI, RectROI, SFRBoxROI

FrequencyUnit = Literal["cy/px", "LW/PH", "lp/mm"]


def convert_sfr_frequency(
    freq_cy_px: float | np.ndarray,
    unit: FrequencyUnit,
    *,
    image_height: int = 1080,
    pixel_pitch_um: float = 2.0,
) -> float | np.ndarray:
    """Convert spatial frequency from native `cy/px` to `cy/px`, `LW/PH`, or `lp/mm`."""
    if unit == "cy/px":
        scale = 1.0
    elif unit == "LW/PH":
        scale = 2.0 * float(max(1, image_height))
    elif unit == "lp/mm":
        pitch_mm = max(1e-6, float(pixel_pitch_um) * 1e-3)
        scale = 1.0 / pitch_mm
    else:
        raise ValueError(f"Unsupported SFR frequency unit: {unit}")

    if isinstance(freq_cy_px, np.ndarray):
        return freq_cy_px * scale
    return float(freq_cy_px) * scale


def _find_mtf_threshold(freqs: np.ndarray, mtf: np.ndarray, threshold: float) -> float:
    """Find the lowest positive frequency where MTF crosses below `threshold` via linear interpolation."""
    if len(freqs) < 2:
        return 0.0
    for i in range(1, len(mtf)):
        if mtf[i] <= threshold:
            y0, y1 = float(mtf[i - 1]), float(mtf[i])
            x0, x1 = float(freqs[i - 1]), float(freqs[i])
            if abs(y0 - y1) < 1e-12:
                return x1
            frac = (y0 - threshold) / (y0 - y1)
            return float(x0 + np.clip(frac, 0.0, 1.0) * (x1 - x0))
    return float(freqs[-1])


class MTFSFRMetric(IQMetric):
    """Slanted-Edge Spatial Frequency Response (ISO 12233 core algorithm).

    - Automatically handles both near-vertical and near-horizontal slanted edges.
    - Computes oversampled ESF (4x) -> LSF -> Hamming window -> FFT normalized SFR on [0, 0.5] cy/px.
    - Reports `mtf50`, `mtf30`, `mtf20`, and `mtf_nyquist` in native `cy/px` (convertible via
      `convert_sfr_frequency`).
    """

    metric_id = "mtf_sfr"
    display_name = "MTF (SFR) 斜邊解析力"
    requires_reference = False

    def _compute_single_roi(
        self, luma: np.ndarray, img_w: int, img_h: int, rect: RectROI
    ) -> dict[str, Any]:
        """Run ISO 12233 slanted-edge SFR on a single RectROI."""
        x0, y0, x1, y1 = rect.clamp_bounds(img_w, img_h)
        patch = luma[y0:y1, x0:x1]

        if patch.shape[0] < 8 or patch.shape[1] < 8:
            raise ValueError("MTF (SFR) ROI must be at least 8x8 pixels.")

        # Determine edge orientation: if horizontal gradient is stronger, edge is near-vertical
        gx = np.abs(np.diff(patch, axis=1)).mean()
        gy = np.abs(np.diff(patch, axis=0)).mean()
        transposed = False
        work = patch
        if gy > gx:
            work = patch.T
            transposed = True

        rows, cols = work.shape
        deriv = np.diff(work, axis=1)
        sign = 1.0 if float(np.mean(deriv)) >= 0.0 else -1.0
        signed_deriv = deriv * sign

        col_idx = np.arange(cols - 1, dtype=np.float64) + 0.5
        row_idx = np.arange(rows, dtype=np.float64)

        weights = np.maximum(signed_deriv, 0.0)
        row_weight_sum = np.sum(weights, axis=1)
        valid_rows = row_weight_sum > (np.max(row_weight_sum) * 0.1 + 1e-9)

        if int(np.sum(valid_rows)) < 4:
            raise ValueError("Insufficient edge contrast detected in MTF (SFR) ROI.")

        centroids = (
            np.sum(weights[valid_rows] * col_idx[np.newaxis, :], axis=1)
            / row_weight_sum[valid_rows]
        )
        valid_y = row_idx[valid_rows]

        slope, intercept = np.polyfit(valid_y, centroids, 1)
        angle_deg = float(np.degrees(np.arctan(slope)))

        oversample = 4
        yy, xx = np.meshgrid(row_idx, np.arange(cols, dtype=np.float64), indexing="ij")
        edge_x = slope * yy + intercept
        dist = xx - edge_x

        max_half_span = min(
            float(np.min(edge_x)),
            float(cols - 1 - np.max(edge_x)),
            cols * 0.45,
        )
        half_span = max(4.0, max_half_span)
        n_bins = max(32, int(round(2.0 * half_span * oversample)))
        if n_bins % 2 == 1:
            n_bins += 1

        bin_edges = np.linspace(-half_span, half_span, n_bins + 1)
        bin_indices = np.digitize(dist.ravel(), bin_edges) - 1
        flat_vals = work.ravel()

        esf = np.full(n_bins, np.nan, dtype=np.float64)
        for b in range(n_bins):
            mask = bin_indices == b
            if np.any(mask):
                esf[b] = float(np.mean(flat_vals[mask]))

        valid_bins = np.isfinite(esf)
        if int(np.sum(valid_bins)) < 8:
            raise ValueError("Failed to construct valid oversampled ESF from ROI.")
        bin_coords = np.arange(n_bins, dtype=np.float64)
        esf = np.interp(bin_coords, bin_coords[valid_bins], esf[valid_bins])

        if len(esf) >= 7:
            _ = savgol_filter

        lsf = np.diff(esf) * sign
        peak_idx = int(np.argmax(np.abs(lsf)))
        n_lsf = len(lsf)
        window = np.hamming(n_lsf)
        shift = peak_idx - (n_lsf // 2)
        centered_win = np.roll(window, shift)
        lsf_win = lsf * centered_win

        n_fft = max(512, 1 << int(np.ceil(np.log2(n_lsf * 4))))
        spectrum = np.abs(np.fft.rfft(lsf_win, n=n_fft))
        dc = float(spectrum[0])
        if dc <= 1e-12:
            raise ValueError("Zero DC component in SFR FFT; check edge contrast.")
        mtf = spectrum / dc

        freqs = np.fft.rfftfreq(n_fft, d=1.0 / oversample)
        nyq_mask = freqs <= 0.500001
        freqs_nyq = freqs[nyq_mask]
        mtf_nyq = np.clip(mtf[nyq_mask], 0.0, 1.5)

        mtf50 = _find_mtf_threshold(freqs_nyq, mtf_nyq, 0.50)
        mtf30 = _find_mtf_threshold(freqs_nyq, mtf_nyq, 0.30)
        mtf20 = _find_mtf_threshold(freqs_nyq, mtf_nyq, 0.20)
        mtf_at_nyq = float(np.interp(0.5, freqs_nyq, mtf_nyq))

        p0_local = (float(intercept), 0.0)
        p1_local = (float(slope * (rows - 1) + intercept), float(rows - 1))
        if transposed:
            line_start = (x0 + p0_local[1], y0 + p0_local[0])
            line_end = (x0 + p1_local[1], y0 + p1_local[0])
        else:
            line_start = (x0 + p0_local[0], y0 + p0_local[1])
            line_end = (x0 + p1_local[0], y0 + p1_local[1])

        return {
            "mtf50_cy_px": mtf50,
            "mtf30_cy_px": mtf30,
            "mtf20_cy_px": mtf20,
            "mtf50_lw_ph": float(convert_sfr_frequency(mtf50, "LW/PH", image_height=img_h)),
            "mtf30_lw_ph": float(convert_sfr_frequency(mtf30, "LW/PH", image_height=img_h)),
            "mtf20_lw_ph": float(convert_sfr_frequency(mtf20, "LW/PH", image_height=img_h)),
            "mtf_nyquist": mtf_at_nyq,
            "edge_angle_deg": angle_deg,
            "curve": (freqs_nyq.tolist(), mtf_nyq.tolist()),
            "overlay": {"type": "edge_line", "start": line_start, "end": line_end},
            "roi_bounds": (x0, y0, x1, y1),
        }

    def compute(
        self,
        image: ImageBuffer,
        reference: ImageBuffer | None = None,
        roi: Any = None,
        options: dict[str, Any] | None = None,
    ) -> MetricResult:
        opts = options or {}
        use_linear = bool(opts.get("linearize", True))

        arr = np.clip(image.data, 0.0, 1.0)
        if use_linear and image.transfer == "sRGB":
            arr = srgb_to_linear(arr)
        luma = rgb_to_luma(arr).astype(np.float64)

        boxes: list[SFRBoxROI]
        if isinstance(roi, MultiSFRROI) and roi.boxes:
            boxes = list(roi.boxes)
        elif isinstance(roi, RectROI):
            boxes = [SFRBoxROI(roi_id=1, rect=roi)]
        else:
            w, h = image.width, image.height
            boxes = [SFRBoxROI(roi_id=1, rect=RectROI(w * 0.3, h * 0.3, w * 0.4, h * 0.4))]

        roi_rows: list[dict[str, Any]] = []
        curves: dict[str, tuple[list[float], list[float]]] = {}
        overlays: list[dict[str, Any]] = []
        first_valid: dict[str, Any] | None = None
        last_error: str = ""

        for box in boxes:
            try:
                res = self._compute_single_roi(luma, image.width, image.height, box.rect)
                if first_valid is None:
                    first_valid = res
                curves[f"sfr_{box.roi_id}"] = res["curve"]
                ov = dict(res["overlay"])
                ov["roi_id"] = box.roi_id
                overlays.append(ov)
                roi_rows.append(
                    {
                        "roi_id": box.roi_id,
                        "mtf50_cy_px": res["mtf50_cy_px"],
                        "mtf30_cy_px": res["mtf30_cy_px"],
                        "mtf20_cy_px": res["mtf20_cy_px"],
                        "mtf50_lw_ph": res["mtf50_lw_ph"],
                        "mtf30_lw_ph": res["mtf30_lw_ph"],
                        "mtf20_lw_ph": res["mtf20_lw_ph"],
                        "mtf_nyquist": res["mtf_nyquist"],
                        "edge_angle_deg": res["edge_angle_deg"],
                        "error": "",
                    }
                )
            except ValueError as exc:
                last_error = str(exc)
                roi_rows.append(
                    {
                        "roi_id": box.roi_id,
                        "mtf50_cy_px": float("nan"),
                        "mtf30_cy_px": float("nan"),
                        "mtf20_cy_px": float("nan"),
                        "mtf50_lw_ph": float("nan"),
                        "mtf30_lw_ph": float("nan"),
                        "mtf20_lw_ph": float("nan"),
                        "mtf_nyquist": float("nan"),
                        "edge_angle_deg": float("nan"),
                        "error": last_error,
                    }
                )

        if first_valid is None:
            raise ValueError(last_error or "Unable to compute MTF (SFR) for any ROI.")

        # Preserve primary "sfr" curve key for backward compatibility
        curves["sfr"] = first_valid["curve"]

        return MetricResult(
            metric_id=self.metric_id,
            display_name=self.display_name,
            summary={
                "mtf50_cy_px": first_valid["mtf50_cy_px"],
                "mtf30_cy_px": first_valid["mtf30_cy_px"],
                "mtf20_cy_px": first_valid["mtf20_cy_px"],
                "mtf50_lw_ph": first_valid["mtf50_lw_ph"],
                "mtf30_lw_ph": first_valid["mtf30_lw_ph"],
                "mtf20_lw_ph": first_valid["mtf20_lw_ph"],
                "mtf_nyquist": first_valid["mtf_nyquist"],
                "edge_angle_deg": first_valid["edge_angle_deg"],
                "roi_count": float(len(boxes)),
            },
            tables={"rois": roi_rows},
            curves=curves,
            overlays=overlays,
            metadata={
                "native_unit": "cy/px",
                "image_height": image.height,
                "image_width": image.width,
                "roi_bounds": first_valid["roi_bounds"],
                "roi_ids": [b.roi_id for b in boxes],
            },
        )
