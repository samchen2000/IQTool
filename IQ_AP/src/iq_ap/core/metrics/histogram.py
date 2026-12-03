"""RGB and Luminance histogram computation."""

from __future__ import annotations

import numpy as np

from iq_ap.core.color_space import rgb_to_luma
from iq_ap.core.image_buffer import ImageBuffer


def compute_histogram(image: ImageBuffer, bins: int = 256) -> dict[str, np.ndarray | float]:
    """Compute RGB and Luma histograms plus highlight/shadow clipping percentages."""
    clipped = np.clip(image.data, 0.0, 1.0)
    luma = rgb_to_luma(clipped)

    hist_y, _ = np.histogram(luma, bins=bins, range=(0.0, 1.0))
    result: dict[str, np.ndarray | float] = {
        "Y": hist_y.astype(np.float32),
        "mean_luma": float(np.mean(luma)),
        "std_luma": float(np.std(luma)),
        "clipped_black_pct": float(np.mean(luma <= 0.002) * 100.0),
        "clipped_white_pct": float(np.mean(luma >= 0.998) * 100.0),
    }
    if clipped.ndim == 3 and clipped.shape[2] == 3:
        for idx, ch in enumerate(("R", "G", "B")):
            h_ch, _ = np.histogram(clipped[:, :, idx], bins=bins, range=(0.0, 1.0))
            result[ch] = h_ch.astype(np.float32)
    else:
        result["R"] = hist_y.astype(np.float32)
        result["G"] = hist_y.astype(np.float32)
        result["B"] = hist_y.astype(np.float32)
    return result
