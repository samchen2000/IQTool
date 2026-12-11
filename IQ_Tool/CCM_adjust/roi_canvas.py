"""
roi_canvas.py
Interactive PyQt6 Canvas supporting draggable 4-corner perspective ROI grid & live split preview
"""
from __future__ import annotations

from typing import Optional
import cv2
import numpy as np
from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QImage, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QWidget


class ROICanvasWidget(QWidget):
    roiChanged = pyqtSignal(np.ndarray)  # Emits (4, 2) normalized corners [TL, TR, BR, BL]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(640, 420)
        self.setMouseTracking(True)

        self._orig_rgb: Optional[np.ndarray] = None
        self._corr_rgb: Optional[np.ndarray] = None
        self._orig_qimg: Optional[QImage] = None
        self._corr_qimg: Optional[QImage] = None

        # Normalized 4-corner quad [TL, TR, BR, BL]
        self.roi = np.array([
            [0.15, 0.16],
            [0.85, 0.16],
            [0.85, 0.84],
            [0.15, 0.84],
        ], dtype=np.float64)
        self.sample_ratio: float = 0.45
        self.preview_mode: str = "roi"  # "roi" | "split" | "corrected"
        self.split_pos: float = 0.50

        self._drag_corner: Optional[int] = None
        self._drag_whole: bool = False
        self._drag_split: bool = False
        self._drag_start_norm: Optional[np.ndarray] = None
        self._drag_start_roi: Optional[np.ndarray] = None

    def set_images(self, orig_rgb: np.ndarray, corr_rgb: Optional[np.ndarray] = None) -> None:
        self._orig_rgb = np.ascontiguousarray(orig_rgb)
        h, w, _ = self._orig_rgb.shape
        self._orig_qimg = QImage(self._orig_rgb.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()

        if corr_rgb is not None:
            self._corr_rgb = np.ascontiguousarray(corr_rgb)
            self._corr_qimg = QImage(self._corr_rgb.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()
        else:
            self._corr_rgb = None
            self._corr_qimg = None
        self.update()

    def set_preview_mode(self, mode: str) -> None:
        self.preview_mode = mode
        self.update()

    def set_sample_ratio(self, ratio: float) -> None:
        self.sample_ratio = float(np.clip(ratio, 0.15, 0.80))
        self.update()

    def reset_roi(self) -> None:
        self.roi = np.array([[0.15, 0.16], [0.85, 0.16], [0.85, 0.84], [0.15, 0.84]], dtype=np.float64)
        self.roiChanged.emit(self.roi.copy())
        self.update()

    def _image_rect(self) -> QRectF:
        if self._orig_qimg is None:
            return QRectF(0, 0, self.width(), self.height())
        iw, ih = self._orig_qimg.width(), self._orig_qimg.height()
        scale = min(self.width() / iw, self.height() / ih)
        rw, rh = iw * scale, ih * scale
        ox, oy = (self.width() - rw) / 2.0, (self.height() - rh) / 2.0
        return QRectF(ox, oy, rw, rh)

    def _to_widget_pt(self, norm_xy: np.ndarray, rect: QRectF) -> QPointF:
        return QPointF(rect.left() + norm_xy[0] * rect.width(), rect.top() + norm_xy[1] * rect.height())

    def _to_norm_pt(self, pos: QPointF, rect: QRectF) -> np.ndarray:
        nx = np.clip((pos.x() - rect.left()) / max(rect.width(), 1.0), 0.0, 1.0)
        ny = np.clip((pos.y() - rect.top()) / max(rect.height(), 1.0), 0.0, 1.0)
        return np.array([nx, ny], dtype=np.float64)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#0E1013"))

        if self._orig_qimg is None:
            painter.setPen(QColor("#9CA3AF"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "請點選「開啟圖片」載入 24 ColorChecker 影像")
            return

        rect = self._image_rect()
        if self.preview_mode == "corrected" and self._corr_qimg is not None:
            painter.drawImage(rect, self._corr_qimg)
        elif self.preview_mode == "split" and self._corr_qimg is not None:
            painter.drawImage(rect, self._orig_qimg)
            split_x = rect.left() + self.split_pos * rect.width()
            painter.save()
            painter.setClipRect(QRectF(split_x, rect.top(), rect.right() - split_x, rect.height()))
            painter.drawImage(rect, self._corr_qimg)
            painter.restore()
            painter.setPen(QPen(QColor("#38BDF8"), 2))
            painter.drawLine(QPointF(split_x, rect.top()), QPointF(split_x, rect.bottom()))
        else:
            painter.drawImage(rect, self._orig_qimg)

        # Draw 4-corner perspective ROI & 24 sampling boxes in ROI mode
        if self.preview_mode == "roi":
            quad_pts = [self._to_widget_pt(self.roi[i], rect) for i in range(4)]
            painter.setPen(QPen(QColor("#38BDF8"), 2))
            painter.setBrush(QColor(56, 189, 248, 16))
            painter.drawPolygon(QPolygonF(quad_pts))

            # Homography from unit square -> widget coordinates
            src_sq = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], dtype=np.float32)
            dst_px = np.array([[p.x(), p.y()] for p in quad_pts], dtype=np.float32)
            H = cv2.getPerspectiveTransform(src_sq, dst_px)

            margin = (1.0 - self.sample_ratio) / 2.0
            dash_pen = QPen(QColor("#38BDF8"), 1.2, Qt.PenStyle.DashLine)
            idx = 1
            for r in range(4):
                for c in range(6):
                    u0, u1 = (c + margin) / 6.0, (c + 1 - margin) / 6.0
                    v0, v1 = (r + margin) / 4.0, (r + 1 - margin) / 4.0
                    cell = np.array([[[u0, v0], [u1, v0], [u1, v1], [u0, v1]]], dtype=np.float32)
                    mapped = cv2.perspectiveTransform(cell, H)[0]
                    poly = QPolygonF([QPointF(pt[0], pt[1]) for pt in mapped])
                    painter.setPen(dash_pen)
                    painter.setBrush(Qt.BrushStyle.NoBrush)
                    painter.drawPolygon(poly)

                    center = np.mean(mapped, axis=0)
                    painter.setPen(QColor("#FFFFFF"))
                    painter.drawText(QRectF(center[0] - 12, center[1] - 8, 24, 16), Qt.AlignmentFlag.AlignCenter, str(idx))
                    idx += 1

            # Draw 4 corner handles
            for i, pt in enumerate(quad_pts):
                painter.setPen(QPen(QColor("#38BDF8"), 2))
                painter.setBrush(QColor("#FFFFFF"))
                painter.drawEllipse(pt, 6, 6)

    def mousePressEvent(self, event) -> None:
        if self._orig_qimg is None:
            return
        rect = self._image_rect()
        pos = event.position()
        norm = self._to_norm_pt(pos, rect)

        if self.preview_mode == "split" and abs(norm[0] - self.split_pos) < 0.025:
            self._drag_split = True
            return

        if self.preview_mode != "roi":
            return

        for i in range(4):
            w_pt = self._to_widget_pt(self.roi[i], rect)
            if (w_pt - pos).manhattanLength() < 18:
                self._drag_corner = i
                return

        # Check if click is inside quad to move entire frame
        poly = QPolygonF([self._to_widget_pt(self.roi[i], rect) for i in range(4)])
        if poly.containsPoint(pos, Qt.FillRule.OddEvenFill):
            self._drag_whole = True
            self._drag_start_norm = norm
            self._drag_start_roi = self.roi.copy()

    def mouseMoveEvent(self, event) -> None:
        if self._orig_qimg is None:
            return
        rect = self._image_rect()
        norm = self._to_norm_pt(event.position(), rect)

        if self._drag_split:
            self.split_pos = float(np.clip(norm[0], 0.02, 0.98))
            self.update()
            return

        if self._drag_corner is not None:
            self.roi[self._drag_corner] = norm
            self.roiChanged.emit(self.roi.copy())
            self.update()
        elif self._drag_whole and self._drag_start_norm is not None and self._drag_start_roi is not None:
            delta = norm - self._drag_start_norm
            shifted = np.clip(self._drag_start_roi + delta, 0.005, 0.995)
            self.roi = shifted
            self.roiChanged.emit(self.roi.copy())
            self.update()

    def mouseReleaseEvent(self, event) -> None:
        self._drag_corner = None
        self._drag_whole = False
        self._drag_split = False
