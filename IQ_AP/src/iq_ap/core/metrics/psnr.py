"""Full-reference Peak Signal-to-Noise Ratio (PSNR) metric."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from iq_ap.core.image_buffer import ImageBuffer
from iq_ap.core.metrics.base import IQMetric, MetricResult
from iq_ap.core.roi import RectROI


class PSNRMetric(IQMetric):
    """Compute PSNR (in dB) between test image and reference image over full image or RectROI."""

    metric_id = "psnr"
    display_name = "PSNR (dB)"
    requires_reference = True

    def compute(
        self,
        image: ImageBuffer,
        reference: ImageBuffer | None = None,
        roi: Any = None,
        options: dict[str, Any] | None = None,
    ) -> MetricResult:
        if reference is None:
            raise ValueError("PSNR requires a reference image.")
        if image.shape != reference.shape:
            raise ValueError(
                f"PSNR requires matching image shapes: test={image.shape}, ref={reference.shape}"
            )

        test_arr = np.clip(image.data, 0.0, 1.0).astype(np.float64)
        ref_arr = np.clip(reference.data, 0.0, 1.0).astype(np.float64)

        if isinstance(roi, RectROI):
            test_arr = roi.slice_array(test_arr)
            ref_arr = roi.slice_array(ref_arr)

        mse = float(np.mean(np.square(test_arr - ref_arr)))
        if mse <= 1e-12:
            psnr_db = float("inf")
        else:
            psnr_db = float(10.0 * math.log10(1.0 / mse))

        return MetricResult(
            metric_id=self.metric_id,
            display_name=self.display_name,
            summary={"psnr_db": psnr_db, "mse": mse},
        )
