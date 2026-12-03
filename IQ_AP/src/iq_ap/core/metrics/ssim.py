"""Full-reference Structural Similarity Index (SSIM) metric (Wang et al. 2004)."""

from __future__ import annotations

from typing import Any

import cv2
import numpy as np

from iq_ap.core.image_buffer import ImageBuffer
from iq_ap.core.metrics.base import IQMetric, MetricResult
from iq_ap.core.roi import RectROI


def _ssim_2d(img1: np.ndarray, img2: np.ndarray) -> float:
    """Compute Gaussian-windowed SSIM on two 2D float64 images in [0, 1]."""
    c1 = (0.01 * 1.0) ** 2
    c2 = (0.03 * 1.0) ** 2

    h, w = img1.shape
    ksize = 11 if min(h, w) >= 11 else (min(h, w) | 1)
    if ksize < 3:
        mu1 = float(np.mean(img1))
        mu2 = float(np.mean(img2))
        v1 = float(np.var(img1))
        v2 = float(np.var(img2))
        cov = float(np.mean((img1 - mu1) * (img2 - mu2)))
        return float(
            ((2 * mu1 * mu2 + c1) * (2 * cov + c2)) / ((mu1**2 + mu2**2 + c1) * (v1 + v2 + c2))
        )

    sigma = 1.5
    mu1 = cv2.GaussianBlur(img1, (ksize, ksize), sigma, borderType=cv2.BORDER_REFLECT101)
    mu2 = cv2.GaussianBlur(img2, (ksize, ksize), sigma, borderType=cv2.BORDER_REFLECT101)

    mu1_sq = mu1 * mu1
    mu2_sq = mu2 * mu2
    mu1_mu2 = mu1 * mu2

    sigma1_sq = (
        cv2.GaussianBlur(img1 * img1, (ksize, ksize), sigma, borderType=cv2.BORDER_REFLECT101)
        - mu1_sq
    )
    sigma2_sq = (
        cv2.GaussianBlur(img2 * img2, (ksize, ksize), sigma, borderType=cv2.BORDER_REFLECT101)
        - mu2_sq
    )
    sigma12 = (
        cv2.GaussianBlur(img1 * img2, (ksize, ksize), sigma, borderType=cv2.BORDER_REFLECT101)
        - mu1_mu2
    )

    num = (2.0 * mu1_mu2 + c1) * (2.0 * sigma12 + c2)
    den = (mu1_sq + mu2_sq + c1) * (np.maximum(0.0, sigma1_sq) + np.maximum(0.0, sigma2_sq) + c2)
    ssim_map = num / np.maximum(den, 1e-12)
    return float(np.mean(ssim_map))


class SSIMMetric(IQMetric):
    """Compute mean SSIM across channels between test image and reference image."""

    metric_id = "ssim"
    display_name = "SSIM"
    requires_reference = True

    def compute(
        self,
        image: ImageBuffer,
        reference: ImageBuffer | None = None,
        roi: Any = None,
        options: dict[str, Any] | None = None,
    ) -> MetricResult:
        if reference is None:
            raise ValueError("SSIM requires a reference image.")
        if image.shape != reference.shape:
            raise ValueError(
                f"SSIM requires matching image shapes: test={image.shape}, ref={reference.shape}"
            )

        test_arr = np.clip(image.data, 0.0, 1.0).astype(np.float64)
        ref_arr = np.clip(reference.data, 0.0, 1.0).astype(np.float64)

        if isinstance(roi, RectROI):
            test_arr = roi.slice_array(test_arr)
            ref_arr = roi.slice_array(ref_arr)

        if test_arr.ndim == 2:
            score = _ssim_2d(test_arr, ref_arr)
        else:
            scores = [
                _ssim_2d(test_arr[:, :, c], ref_arr[:, :, c]) for c in range(test_arr.shape[2])
            ]
            score = float(np.mean(scores))

        return MetricResult(
            metric_id=self.metric_id,
            display_name=self.display_name,
            summary={"ssim": score},
        )
