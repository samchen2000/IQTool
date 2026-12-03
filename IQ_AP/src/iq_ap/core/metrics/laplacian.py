"""No-reference Laplacian variance sharpness metric."""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np

from iq_ap.core.color_space import rgb_to_luma
from iq_ap.core.image_buffer import ImageBuffer
from iq_ap.core.metrics.base import IQMetric, MetricResult
from iq_ap.core.roi import RectROI


class LaplacianSharpnessMetric(IQMetric):
    """Compute Laplacian variance on luminance (scaled to 8-bit [0..255] convention)."""

    metric_id = "laplacian"
    display_name = "Laplacian 銳利度"
    requires_reference = False

    def compute(
        self,
        image: ImageBuffer,
        reference: ImageBuffer | None = None,
        roi: Any = None,
        options: dict[str, Any] | None = None,
    ) -> MetricResult:
        luma = rgb_to_luma(np.clip(image.data, 0.0, 1.0)) * 255.0
        if isinstance(roi, RectROI):
            luma = roi.slice_array(luma)

        lap = cv2.Laplacian(luma.astype(np.float64), cv2.CV_64F, ksize=3)
        variance = float(np.var(lap))
        mean_abs = float(np.mean(np.abs(lap)))

        return MetricResult(
            metric_id=self.metric_id,
            display_name=self.display_name,
            summary={
                "laplacian_var": variance,
                "laplacian_mean_abs": mean_abs,
            },
        )
