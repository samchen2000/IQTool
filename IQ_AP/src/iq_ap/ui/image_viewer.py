"""Interactive PySide6 ImageViewer with zoom, pan, Before/After, Split View, pixel readout, and ROI overlays."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QImage, QMouseEvent, QPainter, QPen, QPixmap, QWheelEvent
from PySide6.QtWidgets import (
    QGraphicsLineItem,
    QGraphicsPixmapItem,
    QGraphicsScene,
    QGraphicsView,
)

from iq_ap.core.image_buffer import ImageBuffer
from iq_ap.core.roi import (
    SNRROI,
    ColorCheckerROI,
    DistortionROI,
    MultiSFRROI,
    RectROI,
    UniformityROI,
)
from iq_ap.ui.roi_overlay import ROIOverlayManager


def _rgb_u8_to_pixmap(rgb_u8: np.ndarray) -> QPixmap:
    arr = np.ascontiguousarray(rgb_u8, dtype=np.uint8)
    h, w, ch = arr.shape
    bytes_per_line = ch * w
    qimg = QImage(arr.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)
    return QPixmap.fromImage(qimg.copy())


class ImageViewer(QGraphicsView):
    """High-responsiveness QGraphicsView supporting zoom/pan, Split View, and ROI editing."""

    pixel_hovered = Signal(int, int, int, int, int)  # x, y, R, G, B
    rect_roi_changed = Signal(object)  # RectROI
    sfr_roi_changed = Signal(object)  # MultiSFRROI
    colorchecker_roi_changed = Signal(object)  # ColorCheckerROI
    colorchecker_patch_selected = Signal(int)  # patch_id 1..24
    uniformity_roi_changed = Signal(object)  # UniformityROI
    snr_roi_changed = Signal(object)  # SNRROI
    snr_patch_selected = Signal(int)  # patch_id 19..24
    distortion_roi_changed = Signal(object)  # DistortionROI

    def __init__(self, parent: object = None) -> None:
        super().__init__(parent)  # type: ignore[arg-type]
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
        )
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setMouseTracking(True)
        self.setBackgroundBrush(QColor(28, 30, 34))

        self._pixmap_item = QGraphicsPixmapItem()
        self._pixmap_item.setZValue(0)
        self._scene.addItem(self._pixmap_item)

        self._split_line = QGraphicsLineItem()
        self._split_line.setPen(QPen(QColor(255, 255, 255, 210), 2.0, Qt.PenStyle.DashLine))
        self._split_line.setZValue(15)
        self._split_line.setVisible(False)
        self._scene.addItem(self._split_line)

        self._source_u8: np.ndarray | None = None
        self._processed_u8: np.ndarray | None = None
        self._compare_mode: str = "after"  # "after", "before", "split"
        self._split_ratio: float = 0.5
        self._first_fit = True

        self.roi_manager = ROIOverlayManager(
            self._scene,
            on_rect_changed=lambda r: self.rect_roi_changed.emit(r),
            on_colorchecker_changed=lambda c: self.colorchecker_roi_changed.emit(c),
            on_patch_selected=lambda pid: self.colorchecker_patch_selected.emit(pid),
            on_uniformity_changed=lambda u: self.uniformity_roi_changed.emit(u),
            on_snr_changed=lambda s: self.snr_roi_changed.emit(s),
            on_snr_patch_selected=lambda pid: self.snr_patch_selected.emit(pid),
            on_distortion_changed=lambda d: self.distortion_roi_changed.emit(d),
            on_sfr_changed=lambda m: self.sfr_roi_changed.emit(m),
        )

    def set_images(
        self, source: ImageBuffer, processed: ImageBuffer, *, reset_view: bool = False
    ) -> None:
        self._source_u8 = source.to_uint8_rgb()
        self._processed_u8 = processed.to_uint8_rgb()
        self._refresh_display()
        if reset_view or self._first_fit:
            self._first_fit = False
            self.fit_in_view()

    def set_compare_mode(self, mode: str) -> None:
        self._compare_mode = mode
        self._refresh_display()

    def set_split_ratio(self, ratio: float) -> None:
        self._split_ratio = float(np.clip(ratio, 0.0, 1.0))
        if self._compare_mode == "split":
            self._refresh_display()

    def _refresh_display(self) -> None:
        if self._processed_u8 is None or self._source_u8 is None:
            return
        h, w = self._processed_u8.shape[:2]

        if self._compare_mode == "before":
            disp = self._source_u8
            self._split_line.setVisible(False)
        elif self._compare_mode == "split" and self._source_u8.shape == self._processed_u8.shape:
            split_x = int(round(w * self._split_ratio))
            disp = self._processed_u8.copy()
            if split_x > 0:
                disp[:, :split_x, :] = self._source_u8[:, :split_x, :]
            self._split_line.setLine(float(split_x), 0.0, float(split_x), float(h))
            self._split_line.setVisible(True)
        else:
            disp = self._processed_u8
            self._split_line.setVisible(False)

        self._pixmap_item.setPixmap(_rgb_u8_to_pixmap(disp))
        self._scene.setSceneRect(0.0, 0.0, float(w), float(h))

    def fit_in_view(self) -> None:
        if self._pixmap_item.pixmap().isNull():
            return
        self.resetTransform()
        self.fitInView(self._pixmap_item, Qt.AspectRatioMode.KeepAspectRatio)

    def zoom_actual_pixels(self) -> None:
        self.resetTransform()

    def wheelEvent(self, event: QWheelEvent) -> None:
        factor = 1.15 if event.angleDelta().y() > 0 else (1.0 / 1.15)
        self.scale(factor, factor)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        super().mouseMoveEvent(event)
        if self._processed_u8 is None:
            return
        scene_pt = self.mapToScene(event.position().toPoint())
        x, y = int(scene_pt.x()), int(scene_pt.y())
        h, w = self._processed_u8.shape[:2]
        if 0 <= x < w and 0 <= y < h:
            r, g, b = (int(v) for v in self._processed_u8[y, x])
            self.pixel_hovered.emit(x, y, r, g, b)

    def show_rect_roi(
        self, roi: RectROI, *, label: str = "ROI", color: QColor | None = None
    ) -> None:
        self.roi_manager.show_rect_roi(roi, label=label, color=color)

    def show_multi_sfr_roi(self, multi_sfr: MultiSFRROI) -> None:
        self.roi_manager.show_multi_sfr_roi(multi_sfr)

    def show_colorchecker_roi(self, cc_roi: ColorCheckerROI, selected_patch_id: int = 1) -> None:
        self.roi_manager.show_colorchecker_roi(cc_roi, selected_patch_id=selected_patch_id)

    def show_uniformity_roi(self, u_roi: UniformityROI, img_w: int, img_h: int) -> None:
        self.roi_manager.show_uniformity_roi(u_roi, img_w, img_h)

    def show_snr_roi(self, snr_roi: SNRROI, selected_patch_id: int = 19) -> None:
        self.roi_manager.show_snr_roi(snr_roi, selected_patch_id=selected_patch_id)

    def show_distortion_roi(self, d_roi: DistortionROI) -> None:
        self.roi_manager.show_distortion_roi(d_roi)

    def clear_rois(self) -> None:
        self.roi_manager.clear()
