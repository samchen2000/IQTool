"""Application state container including Undo/Redo, Preview Proxy, and ROI models."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import cv2
import numpy as np

from iq_ap.core.image_buffer import ImageBuffer
from iq_ap.core.metrics.base import MetricResult
from iq_ap.core.pipeline import PipelineConfig
from iq_ap.core.roi import (
    SNRROI,
    ColorCheckerROI,
    DistortionChartType,
    DistortionROI,
    MultiSFRROI,
    RectROI,
    UniformityROI,
)

ROIMode = Literal["none", "rect", "sfr", "colorchecker", "uniformity", "snr", "distortion"]


def build_preview_proxy(image: ImageBuffer, max_edge: int = 1600) -> ImageBuffer:
    """Downsample large images for responsive interactive preview; keep small images untouched."""
    h, w = image.height, image.width
    longest = max(h, w)
    if longest <= max_edge:
        return image.clone()
    scale = max_edge / float(longest)
    new_w = max(1, int(round(w * scale)))
    new_h = max(1, int(round(h * scale)))
    resized = cv2.resize(image.data, (new_w, new_h), interpolation=cv2.INTER_AREA)
    return image.clone(data=np.ascontiguousarray(resized, dtype=np.float32))


@dataclass
class AppState:
    """Mutable session state managed exclusively by AppController."""

    source_image: ImageBuffer | None = None
    source_path: Path | None = None
    preview_proxy: ImageBuffer | None = None
    reference_image: ImageBuffer | None = None
    reference_path: Path | None = None
    processed_image: ImageBuffer | None = None
    folder_images: list[Path] = field(default_factory=list)

    pipeline_config: PipelineConfig = field(default_factory=PipelineConfig.default)
    undo_stack: list[PipelineConfig] = field(default_factory=list)
    redo_stack: list[PipelineConfig] = field(default_factory=list)
    max_history: int = 40

    roi_mode: ROIMode = "none"
    rect_roi: RectROI | None = None
    sfr_roi: MultiSFRROI | None = None
    sfr_roi_count: int = 1
    colorchecker_roi: ColorCheckerROI | None = None
    uniformity_roi: UniformityROI = field(default_factory=UniformityROI)
    snr_roi: SNRROI | None = None
    distortion_roi: DistortionROI | None = None
    distortion_chart_type: DistortionChartType = "checkerboard"

    metric_results: dict[str, MetricResult] = field(default_factory=dict)

    def push_undo(self) -> None:
        self.undo_stack.append(self.pipeline_config.clone())
        if len(self.undo_stack) > self.max_history:
            self.undo_stack.pop(0)
        self.redo_stack.clear()

    def can_undo(self) -> bool:
        return len(self.undo_stack) > 0

    def can_redo(self) -> bool:
        return len(self.redo_stack) > 0

    def undo(self) -> bool:
        if not self.undo_stack:
            return False
        self.redo_stack.append(self.pipeline_config.clone())
        self.pipeline_config = self.undo_stack.pop()
        return True

    def redo(self) -> bool:
        if not self.redo_stack:
            return False
        self.undo_stack.append(self.pipeline_config.clone())
        self.pipeline_config = self.redo_stack.pop()
        return True

    def reset_rois_for_image(self, image: ImageBuffer) -> None:
        w, h = image.width, image.height
        self.rect_roi = RectROI(w * 0.25, h * 0.25, w * 0.5, h * 0.5)
        self.sfr_roi = MultiSFRROI.from_image_bounds(w, h, count=self.sfr_roi_count)
        self.colorchecker_roi = ColorCheckerROI.from_image_bounds(w, h)
        self.uniformity_roi = UniformityROI(box_ratio=1.0 / 6.0, margin_ratio=0.05)
        self.snr_roi = SNRROI.from_image_bounds(w, h)
        self.distortion_roi = DistortionROI.from_image_bounds(
            w, h, chart_type=self.distortion_chart_type
        )
