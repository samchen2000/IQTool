"""Yocto GStreamer capture (`qtiqmmfsrc`) and objective IQ evaluation (SNR & MTF50)."""

from __future__ import annotations

import csv
import json
import logging
import math
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from core.adb_bridge import YoctoADBBridge
from core.config_loader import AppConfig

logger = logging.getLogger("iq_cli.capture_eval")


class CaptureEvalError(RuntimeError):
    """Raised when image capture or objective IQ evaluation fails."""


@dataclass(frozen=True)
class EvalReport:
    """Structured objective IQ evaluation report for a single iteration or baseline."""

    tag: str
    timestamp: str
    image_path: str
    width: int
    height: int
    snr_db: float
    mtf50_cy_px: float
    baseline_snr_db: float | None = None
    baseline_mtf50_cy_px: float | None = None
    snr_delta_db: float | None = None
    mtf_delta_pct: float | None = None
    over_smoothed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def load_luma_image(
    image_path: str | Path,
    *,
    width: int = 1920,
    height: int = 1080,
) -> np.ndarray:
    """Load a PNG/JPG/BMP/TIFF or raw NV12 `.yuv` frame as float32 luminance in [0, 255]."""
    path = Path(image_path)
    if not path.is_file():
        raise CaptureEvalError(f"找不到影像檔案：{path}")

    if path.suffix.lower() in (".yuv", ".nv12"):
        raw = np.fromfile(str(path), dtype=np.uint8)
        y_size = width * height
        if raw.size < y_size:
            raise CaptureEvalError(
                f"NV12 檔案大小不足 ({raw.size} bytes)，無法解析 {width}x{height} 亮度平面。"
            )
        return raw[:y_size].reshape((height, width)).astype(np.float32)

    # Unicode-safe OpenCV image read on Windows
    buf = np.fromfile(str(path), dtype=np.uint8)
    bgr = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    if bgr is None:
        raise CaptureEvalError(f"無法解碼影像檔案：{path}")
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    return gray.astype(np.float32)


def _crop_norm_roi(
    luma: np.ndarray, roi_norm: tuple[float, float, float, float]
) -> np.ndarray:
    """Crop an image using normalized `[x, y, w, h]` coordinates in `[0, 1]`."""
    h, w = luma.shape[:2]
    rx, ry, rw, rh = roi_norm
    x0 = max(0, min(w - 2, int(round(rx * w))))
    y0 = max(0, min(h - 2, int(round(ry * h))))
    x1 = max(x0 + 2, min(w, int(round((rx + rw) * w))))
    y1 = max(y0 + 2, min(h, int(round((ry + rh) * h))))
    return luma[y0:y1, x0:x1]


def compute_snr_db(luma: np.ndarray, roi_norm: tuple[float, float, float, float]) -> float:
    """Compute gray-patch SNR in dB: `20 * log10(mean / std)`."""
    patch = _crop_norm_roi(luma, roi_norm)
    mean_val = float(np.mean(patch))
    std_val = float(np.std(patch, ddof=1)) if patch.size > 1 else 0.0
    if mean_val <= 1e-6:
        return 0.0
    if std_val <= 1e-6:
        return 60.0  # Cap noiseless synthetic patch at 60 dB
    return float(20.0 * math.log10(mean_val / std_val))


def compute_mtf50_cy_px(
    luma: np.ndarray, roi_norm: tuple[float, float, float, float]
) -> float:
    """Estimate slanted-edge MTF50 (cycles/pixel) from the specified ROI via ESF -> LSF -> FFT."""
    roi = _crop_norm_roi(luma, roi_norm).astype(np.float64)
    if roi.shape[0] < 16 or roi.shape[1] < 16:
        raise CaptureEvalError("MTF50 ROI 過小，至少需要 16x16 像素。")

    # Determine dominant edge orientation (vertical vs horizontal)
    gx = float(np.mean(np.abs(np.diff(roi, axis=1))))
    gy = float(np.mean(np.abs(np.diff(roi, axis=0))))
    if gy > gx:
        roi = roi.T

    # Compute row-wise derivative centroid to align slightly slanted edge
    grad = np.diff(roi, axis=1)
    abs_grad = np.abs(grad)
    row_sums = np.sum(abs_grad, axis=1)
    if float(np.max(row_sums)) <= 1e-6:
        return 0.0

    # Average LSF across rows aligned by sub-pixel edge centroid
    cols = np.arange(grad.shape[1], dtype=np.float64)
    centroids = np.sum(abs_grad * cols[None, :], axis=1) / np.maximum(row_sums, 1e-9)
    rows = np.arange(grad.shape[0], dtype=np.float64)
    slope, intercept = np.polyfit(rows, centroids, 1)

    # 4x oversampled ESF binning
    oversample = 4
    bin_coords: list[np.ndarray] = []
    bin_vals: list[np.ndarray] = []
    x_idx = np.arange(roi.shape[1], dtype=np.float64)
    for r in range(roi.shape[0]):
        edge_pos = slope * r + intercept
        bin_coords.append(x_idx - edge_pos)
        bin_vals.append(roi[r])

    all_pos = np.concatenate(bin_coords)
    all_val = np.concatenate(bin_vals)
    min_p = max(-32.0, float(np.min(all_pos)))
    max_p = min(32.0, float(np.max(all_pos)))
    n_bins = max(32, int(round((max_p - min_p) * oversample)))
    edges = np.linspace(min_p, max_p, n_bins + 1)
    idx = np.clip(np.digitize(all_pos, edges) - 1, 0, n_bins - 1)

    sums = np.bincount(idx, weights=all_val, minlength=n_bins)
    counts = np.bincount(idx, minlength=n_bins)
    valid = counts > 0
    if int(np.sum(valid)) < 8:
        return 0.0

    esf = np.interp(
        np.arange(n_bins, dtype=np.float64),
        np.flatnonzero(valid).astype(np.float64),
        sums[valid] / counts[valid],
    )
    lsf = np.diff(esf)
    window = np.hamming(len(lsf))
    lsf_win = lsf * window

    fft_mag = np.abs(np.fft.rfft(lsf_win))
    if fft_mag[0] <= 1e-9:
        return 0.0
    mtf = fft_mag / fft_mag[0]
    freqs = np.fft.rfftfreq(len(lsf_win), d=1.0 / oversample)

    # Restrict to Nyquist <= 0.5 cy/px and interpolate first crossing of 0.50
    nyq_mask = freqs <= 0.5
    f_nyq = freqs[nyq_mask]
    m_nyq = mtf[nyq_mask]
    for i in range(1, len(m_nyq)):
        if m_nyq[i] <= 0.5:
            m0, m1 = float(m_nyq[i - 1]), float(m_nyq[i])
            f0, f1 = float(f_nyq[i - 1]), float(f_nyq[i])
            if abs(m0 - m1) < 1e-9:
                return f1
            frac = (m0 - 0.5) / (m0 - m1)
            return float(np.clip(f0 + frac * (f1 - f0), 0.0, 0.5))
    return 0.5


class CaptureEvaluator:
    """Captures frames via Yocto `qtiqmmfsrc`, computes SNR/MTF50, and exports JSON/CSV reports."""

    def __init__(self, config: AppConfig, adb: YoctoADBBridge | None = None) -> None:
        self.config = config
        self.adb = adb or YoctoADBBridge(config)

    def capture_from_target(self, tag: str) -> Path:
        """Run `gst-launch-1.0 qtiqmmfsrc` on Yocto and pull the final settled frame."""
        t = self.config.target
        out_dir = self.config.host.capture_dir / tag
        out_dir.mkdir(parents=True, exist_ok=True)

        remote_dir = t.remote_tmp_dir.rstrip("/")
        num_buf = max(1, t.warmup_frames)
        last_idx = num_buf - 1
        remote_pattern = f"{remote_dir}/frame_%02d.yuv"
        remote_last = f"{remote_dir}/frame_{last_idx:02d}.yuv"

        gst_cmd = (
            f"mkdir -p {remote_dir} && rm -f {remote_dir}/frame_*.yuv && "
            f"gst-launch-1.0 -e qtiqmmfsrc num-buffers={num_buf} ! "
            f"video/x-raw,format={t.capture_format},"
            f"width={t.capture_width},height={t.capture_height} ! "
            f"multifilesink location={remote_pattern}"
        )
        logger.info("在目標板執行拍圖 (tag=%s, warmup=%d)", tag, num_buf)
        self.adb.run_shell(gst_cmd, timeout=45.0)

        local_frame = out_dir / f"{tag}.yuv"
        return self.adb.pull_file(remote_last, local_frame)

    def load_baseline_report(self) -> EvalReport | None:
        """Load the saved baseline evaluation report from `./captures/baseline/report.json`."""
        candidates = [
            self.config.host.capture_dir / "baseline" / "report.json",
        ]
        # Also search any baseline_* folder if exact `baseline` does not exist
        if self.config.host.capture_dir.is_dir():
            for p in sorted(self.config.host.capture_dir.glob("baseline*/report.json")):
                if p not in candidates:
                    candidates.append(p)

        for path in candidates:
            if path.is_file():
                data = json.loads(path.read_text(encoding="utf-8"))
                return EvalReport(**data)
        return None

    def evaluate(
        self,
        tag: str,
        *,
        image_path: str | Path | None = None,
        compare_baseline: bool = False,
    ) -> EvalReport:
        """Capture (or load offline) an image, compute SNR & MTF50, and write JSON/CSV reports."""
        out_dir = self.config.host.capture_dir / tag
        out_dir.mkdir(parents=True, exist_ok=True)

        frame_path = (
            Path(image_path).resolve()
            if image_path is not None
            else self.capture_from_target(tag)
        )

        luma = load_luma_image(
            frame_path,
            width=self.config.target.capture_width,
            height=self.config.target.capture_height,
        )
        h, w = luma.shape[:2]
        snr_db = compute_snr_db(luma, self.config.evaluation.snr_roi_norm)
        mtf50 = compute_mtf50_cy_px(luma, self.config.evaluation.mtf_roi_norm)

        base_snr: float | None = None
        base_mtf: float | None = None
        snr_delta: float | None = None
        mtf_delta_pct: float | None = None
        over_smoothed = False

        if compare_baseline:
            baseline = self.load_baseline_report()
            if baseline is not None:
                base_snr = baseline.snr_db
                base_mtf = baseline.mtf50_cy_px
                snr_delta = snr_db - base_snr
                if base_mtf > 1e-6:
                    mtf_delta_pct = ((mtf50 - base_mtf) / base_mtf) * 100.0
                    drop_ratio = (base_mtf - mtf50) / base_mtf
                    over_smoothed = drop_ratio > self.config.evaluation.max_mtf_drop_ratio

        report = EvalReport(
            tag=tag,
            timestamp=datetime.now().isoformat(timespec="seconds"),
            image_path=str(frame_path),
            width=w,
            height=h,
            snr_db=round(snr_db, 3),
            mtf50_cy_px=round(mtf50, 4),
            baseline_snr_db=round(base_snr, 3) if base_snr is not None else None,
            baseline_mtf50_cy_px=round(base_mtf, 4) if base_mtf is not None else None,
            snr_delta_db=round(snr_delta, 3) if snr_delta is not None else None,
            mtf_delta_pct=round(mtf_delta_pct, 2) if mtf_delta_pct is not None else None,
            over_smoothed=over_smoothed,
        )

        self._write_reports(out_dir, report)
        return report

    @staticmethod
    def _write_reports(out_dir: Path, report: EvalReport) -> None:
        json_path = out_dir / "report.json"
        json_path.write_text(
            json.dumps(report.to_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        csv_path = out_dir / "report.csv"
        row = report.to_dict()
        with csv_path.open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(row.keys()))
            writer.writeheader()
            writer.writerow(row)
        logger.info("已寫入評估報表：%s", json_path)
