"""Interactive PySide6 QGraphicsItem ROI overlays (Rect, SFR, ColorChecker 4-corner + 24 patches, 5-zone Uniformity)."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPen, QPolygonF
from PySide6.QtWidgets import (
    QGraphicsEllipseItem,
    QGraphicsItem,
    QGraphicsPolygonItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsSimpleTextItem,
)

from iq_ap.core.roi import ColorCheckerROI, PatchROI, RectROI, UniformityROI


class _DraggableCornerHandle(QGraphicsEllipseItem):
    """Draggable corner handle for RectROI or ColorChecker 4-corner alignment."""

    def __init__(
        self,
        index: int,
        x: float,
        y: float,
        on_moved: Callable[[int, float, float], None],
        radius: float = 6.0,
        color: QColor | None = None,
    ) -> None:
        super().__init__(-radius, -radius, radius * 2.0, radius * 2.0)
        self.index = index
        self._on_moved = on_moved
        self._suppress = False
        self.setPos(x, y)
        self.setZValue(30)
        c = color or QColor(255, 80, 80)
        self.setBrush(QBrush(c))
        self.setPen(QPen(Qt.GlobalColor.white, 1.5))
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def set_position_silent(self, x: float, y: float) -> None:
        self._suppress = True
        self.setPos(x, y)
        self._suppress = False

    def itemChange(self, change: QGraphicsItem.GraphicsItemChange, value: object) -> object:
        if (
            change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged
            and not self._suppress
            and isinstance(value, QPointF)
        ):
            self._on_moved(self.index, float(value.x()), float(value.y()))
        return super().itemChange(change, value)


class _DraggablePatchItem(QGraphicsRectItem):
    """Individually selectable and draggable ColorChecker patch ROI box."""

    def __init__(
        self,
        patch: PatchROI,
        on_selected: Callable[[int], None],
        on_moved: Callable[[int, float, float], None],
    ) -> None:
        super().__init__(-patch.width * 0.5, -patch.height * 0.5, patch.width, patch.height)
        self.patch_id = patch.patch_id
        self._on_selected = on_selected
        self._on_moved = on_moved
        self._suppress = False
        self._selected = False
        self._overridden = patch.overridden

        self.setPos(patch.cx, patch.cy)
        self.setZValue(25)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setCursor(Qt.CursorShape.SizeAllCursor)

        self._label = QGraphicsSimpleTextItem(str(patch.patch_id), self)
        font = QFont()
        font.setPointSize(8)
        font.setBold(True)
        self._label.setFont(font)
        self._label.setBrush(QBrush(Qt.GlobalColor.white))
        self._label.setPos(-6, -7)
        self._update_style()

    def sync_from_patch(self, patch: PatchROI, *, selected: bool) -> None:
        self._suppress = True
        self._overridden = patch.overridden
        self._selected = selected
        self.setRect(-patch.width * 0.5, -patch.height * 0.5, patch.width, patch.height)
        self.setPos(patch.cx, patch.cy)
        self._update_style()
        self._suppress = False

    def _update_style(self) -> None:
        if self._selected:
            pen = QPen(QColor(0, 255, 128), 2.5)
            brush = QBrush(QColor(0, 255, 128, 45))
        elif self._overridden:
            pen = QPen(QColor(0, 220, 255), 2.0)
            brush = QBrush(QColor(0, 220, 255, 35))
        else:
            pen = QPen(QColor(255, 220, 0), 1.5)
            brush = QBrush(QColor(255, 220, 0, 25))
        self.setPen(pen)
        self.setBrush(brush)

    def mousePressEvent(self, event: object) -> None:
        self._on_selected(self.patch_id)
        super().mousePressEvent(event)  # type: ignore[arg-type]

    def itemChange(self, change: QGraphicsItem.GraphicsItemChange, value: object) -> object:
        if (
            change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged
            and not self._suppress
            and isinstance(value, QPointF)
        ):
            self._on_moved(self.patch_id, float(value.x()), float(value.y()))
        return super().itemChange(change, value)


class ROIOverlayManager:
    """Manages active interactive ROI overlays on a QGraphicsScene."""

    def __init__(
        self,
        scene: QGraphicsScene,
        on_rect_changed: Callable[[RectROI], None],
        on_colorchecker_changed: Callable[[ColorCheckerROI], None],
        on_patch_selected: Callable[[int], None],
    ) -> None:
        self.scene = scene
        self._on_rect_changed = on_rect_changed
        self._on_cc_changed = on_colorchecker_changed
        self._on_patch_selected = on_patch_selected

        self._items: list[QGraphicsItem] = []
        self._rect_box: QGraphicsRectItem | None = None
        self._rect_handles: list[_DraggableCornerHandle] = []
        self._active_rect: RectROI | None = None

        self._cc_roi: ColorCheckerROI | None = None
        self._cc_poly: QGraphicsPolygonItem | None = None
        self._cc_handles: list[_DraggableCornerHandle] = []
        self._cc_patch_items: list[_DraggablePatchItem] = []
        self._selected_patch_id: int = 1

    def clear(self) -> None:
        for item in self._items:
            if item.scene() is self.scene:
                self.scene.removeItem(item)
        self._items.clear()
        self._rect_box = None
        self._rect_handles.clear()
        self._active_rect = None
        self._cc_roi = None
        self._cc_poly = None
        self._cc_handles.clear()
        self._cc_patch_items.clear()

    def show_rect_roi(
        self, roi: RectROI, *, label: str = "ROI", color: QColor | None = None
    ) -> None:
        self.clear()
        self._active_rect = RectROI(roi.x, roi.y, roi.width, roi.height)
        c = color or QColor(0, 220, 255)

        box = QGraphicsRectItem(QRectF(roi.x, roi.y, roi.width, roi.height))
        box.setPen(QPen(c, 2.0))
        box.setBrush(QBrush(QColor(c.red(), c.green(), c.blue(), 25)))
        box.setZValue(20)
        self.scene.addItem(box)
        self._items.append(box)
        self._rect_box = box

        txt = QGraphicsSimpleTextItem(label, box)
        txt.setBrush(QBrush(c))
        txt.setPos(roi.x + 4, max(0.0, roi.y - 18))

        pts = [
            (roi.x, roi.y),
            (roi.x + roi.width, roi.y + roi.height),
        ]
        for idx, (hx, hy) in enumerate(pts):
            h = _DraggableCornerHandle(idx, hx, hy, self._on_rect_handle_moved, color=c)
            self.scene.addItem(h)
            self._items.append(h)
            self._rect_handles.append(h)

    def _on_rect_handle_moved(self, index: int, x: float, y: float) -> None:
        if self._active_rect is None or self._rect_box is None or len(self._rect_handles) < 2:
            return
        p0 = self._rect_handles[0].pos()
        p1 = self._rect_handles[1].pos()
        x0, x1 = min(p0.x(), p1.x()), max(p0.x(), p1.x())
        y0, y1 = min(p0.y(), p1.y()), max(p0.y(), p1.y())
        self._active_rect = RectROI(x0, y0, max(8.0, x1 - x0), max(8.0, y1 - y0))
        self._rect_box.setRect(
            QRectF(
                self._active_rect.x,
                self._active_rect.y,
                self._active_rect.width,
                self._active_rect.height,
            )
        )
        self._on_rect_changed(self._active_rect)

    def show_colorchecker_roi(self, cc_roi: ColorCheckerROI, selected_patch_id: int = 1) -> None:
        self.clear()
        self._cc_roi = cc_roi
        self._selected_patch_id = selected_patch_id

        poly = QGraphicsPolygonItem(QPolygonF([QPointF(x, y) for x, y in cc_roi.corners]))
        poly.setPen(QPen(QColor(255, 160, 0), 2.0, Qt.PenStyle.DashLine))
        poly.setZValue(20)
        self.scene.addItem(poly)
        self._items.append(poly)
        self._cc_poly = poly

        for patch in cc_roi.patches:
            p_item = _DraggablePatchItem(
                patch,
                on_selected=self._handle_patch_selected,
                on_moved=self._handle_patch_moved,
            )
            p_item.sync_from_patch(patch, selected=(patch.patch_id == selected_patch_id))
            self.scene.addItem(p_item)
            self._items.append(p_item)
            self._cc_patch_items.append(p_item)

        corner_colors = [
            QColor(255, 70, 70),
            QColor(70, 220, 70),
            QColor(70, 140, 255),
            QColor(255, 220, 70),
        ]
        for idx, (cx, cy) in enumerate(cc_roi.corners):
            h = _DraggableCornerHandle(
                idx, cx, cy, self._handle_cc_corner_moved, radius=7.0, color=corner_colors[idx]
            )
            self.scene.addItem(h)
            self._items.append(h)
            self._cc_handles.append(h)

    def refresh_colorchecker_patches(self, selected_patch_id: int | None = None) -> None:
        if self._cc_roi is None:
            return
        if selected_patch_id is not None:
            self._selected_patch_id = selected_patch_id
        if self._cc_poly is not None:
            self._cc_poly.setPolygon(QPolygonF([QPointF(x, y) for x, y in self._cc_roi.corners]))
        for item, patch in zip(self._cc_patch_items, self._cc_roi.patches, strict=True):
            item.sync_from_patch(patch, selected=(patch.patch_id == self._selected_patch_id))

    def _handle_cc_corner_moved(self, index: int, x: float, y: float) -> None:
        if self._cc_roi is None:
            return
        self._cc_roi.corners[index] = (x, y)
        self._cc_roi.recompute_patches(respect_overrides=True)
        self.refresh_colorchecker_patches()
        self._on_cc_changed(self._cc_roi)

    def _handle_patch_selected(self, patch_id: int) -> None:
        self._selected_patch_id = patch_id
        self.refresh_colorchecker_patches(selected_patch_id=patch_id)
        self._on_patch_selected(patch_id)

    def _handle_patch_moved(self, patch_id: int, cx: float, cy: float) -> None:
        if self._cc_roi is None:
            return
        self._cc_roi.set_patch(patch_id, cx=cx, cy=cy)
        self._selected_patch_id = patch_id
        self.refresh_colorchecker_patches(selected_patch_id=patch_id)
        self._on_cc_changed(self._cc_roi)
        self._on_patch_selected(patch_id)

    def show_uniformity_roi(self, u_roi: UniformityROI, img_w: int, img_h: int) -> None:
        self.clear()
        zones = u_roi.build_zones(img_w, img_h)
        for zone in zones:
            c = QColor(0, 255, 140) if zone.name == "Center" else QColor(255, 190, 0)
            r = zone.rect
            box = QGraphicsRectItem(QRectF(r.x, r.y, r.width, r.height))
            box.setPen(QPen(c, 2.0))
            box.setBrush(QBrush(QColor(c.red(), c.green(), c.blue(), 35)))
            box.setZValue(20)
            self.scene.addItem(box)
            self._items.append(box)

            txt = QGraphicsSimpleTextItem(zone.name, box)
            txt.setBrush(QBrush(c))
            txt.setPos(r.x + 3, r.y + 3)
