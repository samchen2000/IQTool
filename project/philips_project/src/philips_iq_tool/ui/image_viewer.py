"""High-efficiency QGraphicsView-based image viewer with centered zoom and pan."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap, QResizeEvent, QWheelEvent
from PySide6.QtWidgets import QGraphicsPixmapItem, QGraphicsScene, QGraphicsView


class ImageViewerWidget(QGraphicsView):
    """Smooth UVC camera viewer supporting centered fit, wheel zoom, drag pan, and 1:1 view."""

    zoom_changed = Signal(float)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)

        self._pixmap_item = QGraphicsPixmapItem()
        self._pixmap_item.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self._scene.addItem(self._pixmap_item)

        self._has_image = False
        self._is_fit_mode = True
        self._last_image_size: tuple[int, int] = (0, 0)
        self._zoom_factor = 1.0

        self.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
        )
        self.setBackgroundBrush(QColor("#14161a"))
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setFrameShape(QGraphicsView.Shape.NoFrame)

    @property
    def has_image(self) -> bool:
        return self._has_image

    @property
    def zoom_factor(self) -> float:
        return self._zoom_factor

    def current_pixmap(self) -> QPixmap | None:
        if not self._has_image:
            return None
        return self._pixmap_item.pixmap()

    def set_image(self, image: QImage) -> None:
        """Update displayed frame from a QImage, keeping it centered on fit or resize."""
        pixmap = QPixmap.fromImage(image)
        size = (pixmap.width(), pixmap.height())
        size_changed = size != self._last_image_size

        self._pixmap_item.setPixmap(pixmap)
        self._pixmap_item.setPos(0.0, 0.0)
        self._scene.setSceneRect(QRectF(pixmap.rect()))

        if not self._has_image or size_changed:
            self._has_image = True
            self._last_image_size = size
            if self._is_fit_mode or size_changed:
                self.fit_to_view()
            else:
                self.centerOn(self._pixmap_item)

    def clear_image(self) -> None:
        """Reset viewer to empty placeholder state."""
        self._pixmap_item.setPixmap(QPixmap())
        self._scene.setSceneRect(QRectF(0.0, 0.0, 0.0, 0.0))
        self._has_image = False
        self._is_fit_mode = True
        self._last_image_size = (0, 0)
        self._zoom_factor = 1.0
        self.resetTransform()
        self.zoom_changed.emit(self._zoom_factor)
        self.viewport().update()

    def fit_to_view(self) -> None:
        """Scale and center image to fit inside the current viewport while keeping aspect ratio."""
        if not self._has_image:
            return
        self._is_fit_mode = True
        prev_anchor = self.transformationAnchor()
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        try:
            self.resetTransform()
            self.fitInView(self._pixmap_item, Qt.AspectRatioMode.KeepAspectRatio)
            self.centerOn(self._pixmap_item)
        finally:
            self.setTransformationAnchor(prev_anchor)
        self._zoom_factor = self.transform().m11()
        self.zoom_changed.emit(self._zoom_factor)

    def reset_zoom(self) -> None:
        """Display the image centered at 100% (1:1 pixel) scale."""
        if not self._has_image:
            return
        self._is_fit_mode = False
        self.resetTransform()
        self.centerOn(self._pixmap_item)
        self._zoom_factor = 1.0
        self.zoom_changed.emit(self._zoom_factor)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if self._has_image:
            if self._is_fit_mode:
                self.fit_to_view()
            else:
                self.centerOn(self._pixmap_item)

    def wheelEvent(self, event: QWheelEvent) -> None:
        if not self._has_image:
            super().wheelEvent(event)
            return

        delta = event.angleDelta().y()
        if delta == 0:
            return

        factor = 1.15 if delta > 0 else 1.0 / 1.15
        new_zoom = self._zoom_factor * factor
        if 0.1 <= new_zoom <= 20.0:
            self._is_fit_mode = False
            self.scale(factor, factor)
            self._zoom_factor = new_zoom
            self.zoom_changed.emit(self._zoom_factor)
        event.accept()

    def drawForeground(self, painter: QPainter, rect) -> None:
        super().drawForeground(painter, rect)
        if not self._has_image:
            painter.save()
            painter.resetTransform()
            painter.setPen(QColor("#8c96a6"))
            painter.drawText(
                self.viewport().rect(),
                Qt.AlignmentFlag.AlignCenter,
                "尚未開啟 UVC Camera\n請於上方工具列選擇相機並點擊「開啟相機」",
            )
            painter.restore()
