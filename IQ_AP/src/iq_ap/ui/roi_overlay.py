"""Interactive PySide6 QGraphicsItem ROI overlays (Rect, SFR, ColorChecker 4-corner + 24 patches, 5-zone Uniformity)."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QFont,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)
from PySide6.QtWidgets import (
    QGraphicsEllipseItem,
    QGraphicsItem,
    QGraphicsPolygonItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsSimpleTextItem,
)

from iq_ap.core.roi import (
    SFR_ROI_COLORS,
    SNRROI,
    ColorCheckerROI,
    DistortionROI,
    MultiSFRROI,
    PatchROI,
    RectROI,
    UniformityROI,
)


def _create_red_hand_cursor() -> QCursor:
    """Create a high-visibility red hand cursor for stretchable corner handles."""
    size = 24
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    # Stylized open-hand / grab silhouette pointing up-left
    hand = QPainterPath()
    hand.moveTo(9, 13)
    hand.lineTo(9, 4)
    hand.lineTo(11.5, 4)
    hand.lineTo(11.5, 10)
    hand.lineTo(12.5, 10)
    hand.lineTo(12.5, 3)
    hand.lineTo(15, 3)
    hand.lineTo(15, 10)
    hand.lineTo(16, 10)
    hand.lineTo(16, 4.5)
    hand.lineTo(18.5, 4.5)
    hand.lineTo(18.5, 11)
    hand.lineTo(19.5, 11)
    hand.lineTo(19.5, 7)
    hand.lineTo(21.5, 7)
    hand.lineTo(21.5, 15.5)
    hand.lineTo(18.5, 21)
    hand.lineTo(10, 21)
    hand.lineTo(5.5, 14.5)
    hand.lineTo(7.5, 12.5)
    hand.closeSubpath()

    painter.setPen(QPen(Qt.GlobalColor.white, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    painter.setBrush(QBrush(QColor(235, 35, 35)))
    painter.drawPath(hand)
    painter.end()

    return QCursor(pixmap, 12, 10)


class _DraggableCornerHandle(QGraphicsEllipseItem):
    """Draggable corner handle for RectROI, SFR ROI, or ColorChecker 4-corner alignment."""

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
        self._base_pen = QPen(Qt.GlobalColor.white, 1.5)
        self._hover_pen = QPen(QColor(255, 60, 60), 2.2)
        self.setPos(x, y)
        self.setZValue(30)
        c = color or QColor(255, 80, 80)
        self.setBrush(QBrush(c))
        self.setPen(self._base_pen)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setAcceptHoverEvents(True)
        self._red_hand_cursor = _create_red_hand_cursor()
        self.setCursor(self._red_hand_cursor)

    def set_position_silent(self, x: float, y: float) -> None:
        self._suppress = True
        self.setPos(x, y)
        self._suppress = False

    def hoverEnterEvent(self, event: object) -> None:
        self.setCursor(self._red_hand_cursor)
        self.setPen(self._hover_pen)
        self.setScale(1.25)
        super().hoverEnterEvent(event)  # type: ignore[arg-type]

    def hoverLeaveEvent(self, event: object) -> None:
        self.setPen(self._base_pen)
        self.setScale(1.0)
        super().hoverLeaveEvent(event)  # type: ignore[arg-type]

    def itemChange(self, change: QGraphicsItem.GraphicsItemChange, value: object) -> object:
        if (
            change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged
            and not self._suppress
            and isinstance(value, QPointF)
        ):
            self._on_moved(self.index, float(value.x()), float(value.y()))
        return super().itemChange(change, value)


class _DraggableRectBox(QGraphicsRectItem):
    """Movable rectangular ROI box (used by General RectROI and MTF/SFR ROI)."""

    def __init__(
        self,
        x: float,
        y: float,
        width: float,
        height: float,
        color: QColor,
        on_moved: Callable[[float, float], None],
    ) -> None:
        super().__init__(0.0, 0.0, width, height)
        self._on_moved = on_moved
        self._suppress = False
        self.setPos(x, y)
        self.setPen(QPen(color, 2.0))
        self.setBrush(QBrush(QColor(color.red(), color.green(), color.blue(), 25)))
        self.setZValue(20)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setCursor(Qt.CursorShape.SizeAllCursor)

    def sync_geometry_silent(self, x: float, y: float, width: float, height: float) -> None:
        self._suppress = True
        self.setPos(x, y)
        self.setRect(0.0, 0.0, width, height)
        self._suppress = False

    def itemChange(self, change: QGraphicsItem.GraphicsItemChange, value: object) -> object:
        if (
            change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged
            and not self._suppress
            and isinstance(value, QPointF)
        ):
            self._on_moved(float(value.x()), float(value.y()))
        return super().itemChange(change, value)


class _DraggableUniformityBox(QGraphicsRectItem):
    """Movable sampling zone box for 5-zone Uniformity analysis."""

    def __init__(
        self,
        zone_name: str,
        x: float,
        y: float,
        width: float,
        height: float,
        img_w: int,
        img_h: int,
        color: QColor,
        on_moved: Callable[[str, float, float], None],
    ) -> None:
        super().__init__(0.0, 0.0, width, height)
        self.zone_name = zone_name
        self._img_w = img_w
        self._img_h = img_h
        self._on_moved = on_moved
        self._suppress = False

        self.setPos(x, y)
        self.setPen(QPen(color, 2.0))
        self.setBrush(QBrush(QColor(color.red(), color.green(), color.blue(), 35)))
        self.setZValue(20)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setCursor(Qt.CursorShape.SizeAllCursor)

        txt = QGraphicsSimpleTextItem(zone_name, self)
        txt.setBrush(QBrush(color))
        txt.setPos(3.0, 3.0)

    def itemChange(self, change: QGraphicsItem.GraphicsItemChange, value: object) -> object:
        if (
            change == QGraphicsItem.GraphicsItemChange.ItemPositionChange
            and not self._suppress
            and isinstance(value, QPointF)
        ):
            max_x = max(0.0, self._img_w - self.rect().width())
            max_y = max(0.0, self._img_h - self.rect().height())
            cx = max(0.0, min(max_x, float(value.x())))
            cy = max(0.0, min(max_y, float(value.y())))
            return QPointF(cx, cy)
        if (
            change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged
            and not self._suppress
            and isinstance(value, QPointF)
        ):
            self._on_moved(self.zone_name, float(value.x()), float(value.y()))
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
        on_uniformity_changed: Callable[[UniformityROI], None] | None = None,
        on_snr_changed: Callable[[SNRROI], None] | None = None,
        on_snr_patch_selected: Callable[[int], None] | None = None,
        on_distortion_changed: Callable[[DistortionROI], None] | None = None,
        on_sfr_changed: Callable[[MultiSFRROI], None] | None = None,
    ) -> None:
        self.scene = scene
        self._on_rect_changed = on_rect_changed
        self._on_cc_changed = on_colorchecker_changed
        self._on_patch_selected = on_patch_selected
        self._on_uniformity_changed = on_uniformity_changed
        self._on_snr_changed = on_snr_changed
        self._on_snr_patch_selected = on_snr_patch_selected
        self._on_distortion_changed = on_distortion_changed
        self._on_sfr_changed = on_sfr_changed

        self._items: list[QGraphicsItem] = []
        self._rect_box: _DraggableRectBox | None = None
        self._rect_handles: list[_DraggableCornerHandle] = []
        self._active_rect: RectROI | None = None

        self._multi_sfr: MultiSFRROI | None = None
        self._sfr_boxes: dict[int, _DraggableRectBox] = {}
        self._sfr_handles: dict[int, list[_DraggableCornerHandle]] = {}

        self._cc_roi: ColorCheckerROI | None = None
        self._cc_poly: QGraphicsPolygonItem | None = None
        self._cc_handles: list[_DraggableCornerHandle] = []
        self._cc_patch_items: list[_DraggablePatchItem] = []
        self._selected_patch_id: int = 1

        self._u_roi: UniformityROI | None = None

        self._snr_roi: SNRROI | None = None
        self._snr_box: _DraggableRectBox | None = None
        self._snr_handles: list[_DraggableCornerHandle] = []
        self._snr_patch_items: list[_DraggablePatchItem] = []
        self._selected_snr_patch_id: int = 19

        self._dist_roi: DistortionROI | None = None
        self._dist_box: _DraggableRectBox | None = None
        self._dist_handles: list[_DraggableCornerHandle] = []

    def clear(self) -> None:
        for item in self._items:
            if item.scene() is self.scene:
                self.scene.removeItem(item)
        self._items.clear()
        self._rect_box = None
        self._rect_handles.clear()
        self._active_rect = None
        self._multi_sfr = None
        self._sfr_boxes.clear()
        self._sfr_handles.clear()
        self._cc_roi = None
        self._cc_poly = None
        self._cc_handles.clear()
        self._cc_patch_items.clear()
        self._u_roi = None
        self._snr_roi = None
        self._snr_box = None
        self._snr_handles.clear()
        self._snr_patch_items.clear()
        self._dist_roi = None
        self._dist_box = None
        self._dist_handles.clear()

    def show_rect_roi(
        self, roi: RectROI, *, label: str = "ROI", color: QColor | None = None
    ) -> None:
        self.clear()
        self._active_rect = RectROI(roi.x, roi.y, roi.width, roi.height)
        c = color or QColor(0, 220, 255)

        box = _DraggableRectBox(
            roi.x, roi.y, roi.width, roi.height, c, self._on_rect_box_moved
        )
        self.scene.addItem(box)
        self._items.append(box)
        self._rect_box = box

        txt = QGraphicsSimpleTextItem(label, box)
        txt.setBrush(QBrush(c))
        txt.setPos(4.0, -18.0)

        # 4 corner handles: 0=TL, 1=TR, 2=BR, 3=BL
        pts = [
            (roi.x, roi.y),
            (roi.x + roi.width, roi.y),
            (roi.x + roi.width, roi.y + roi.height),
            (roi.x, roi.y + roi.height),
        ]
        for idx, (hx, hy) in enumerate(pts):
            h = _DraggableCornerHandle(idx, hx, hy, self._on_rect_handle_moved, color=c)
            self.scene.addItem(h)
            self._items.append(h)
            self._rect_handles.append(h)

    def _on_rect_box_moved(self, new_x: float, new_y: float) -> None:
        if self._active_rect is None or len(self._rect_handles) < 4:
            return
        w, h = self._active_rect.width, self._active_rect.height
        self._active_rect = RectROI(new_x, new_y, w, h)
        pts = [
            (new_x, new_y),
            (new_x + w, new_y),
            (new_x + w, new_y + h),
            (new_x, new_y + h),
        ]
        for handle, (hx, hy) in zip(self._rect_handles, pts, strict=True):
            handle.set_position_silent(hx, hy)
        self._on_rect_changed(self._active_rect)

    def _on_rect_handle_moved(self, index: int, x: float, y: float) -> None:
        if self._active_rect is None or self._rect_box is None or len(self._rect_handles) < 4:
            return
        opposite_idx = (index + 2) % 4
        opp = self._rect_handles[opposite_idx].pos()
        x0, x1 = min(x, float(opp.x())), max(x, float(opp.x()))
        y0, y1 = min(y, float(opp.y())), max(y, float(opp.y()))
        new_w = max(8.0, x1 - x0)
        new_h = max(8.0, y1 - y0)

        self._active_rect = RectROI(x0, y0, new_w, new_h)
        self._rect_box.sync_geometry_silent(x0, y0, new_w, new_h)

        pts = [
            (x0, y0),
            (x0 + new_w, y0),
            (x0 + new_w, y0 + new_h),
            (x0, y0 + new_h),
        ]
        for i, (handle, (hx, hy)) in enumerate(zip(self._rect_handles, pts, strict=True)):
            if i != index:
                handle.set_position_silent(hx, hy)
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
        self._u_roi = u_roi
        zones = u_roi.build_zones(img_w, img_h)
        for zone in zones:
            c = QColor(0, 255, 140) if zone.name == "Center" else QColor(255, 190, 0)
            r = zone.rect
            box = _DraggableUniformityBox(
                zone.name,
                r.x,
                r.y,
                r.width,
                r.height,
                img_w,
                img_h,
                c,
                self._handle_uniformity_zone_moved,
            )
            self.scene.addItem(box)
            self._items.append(box)

    def _handle_uniformity_zone_moved(self, zone_name: str, x: float, y: float) -> None:
        if self._u_roi is None:
            return
        self._u_roi.set_zone_position(zone_name, x, y)
        if self._on_uniformity_changed is not None:
            self._on_uniformity_changed(self._u_roi)

    def show_snr_roi(self, snr_roi: SNRROI, selected_patch_id: int = 19) -> None:
        """Display SNR (#19-#24) as a movable, stretchable axis-aligned rectangle (no perspective skew)."""
        self.clear()
        self._snr_roi = snr_roi
        self._selected_snr_patch_id = selected_patch_id

        rect = snr_roi.bounding_rect()
        snr_roi.set_rect(rect, respect_overrides=True)
        c = QColor(80, 220, 255)

        box = _DraggableRectBox(
            rect.x, rect.y, rect.width, rect.height, c, self._handle_snr_box_moved
        )
        self.scene.addItem(box)
        self._items.append(box)
        self._snr_box = box

        txt = QGraphicsSimpleTextItem("SNR (#19~#24)", box)
        txt.setBrush(QBrush(c))
        txt.setPos(4.0, -18.0)

        for patch in snr_roi.patches:
            p_item = _DraggablePatchItem(
                patch,
                on_selected=self._handle_snr_patch_selected,
                on_moved=self._handle_snr_patch_moved,
            )
            p_item.sync_from_patch(patch, selected=(patch.patch_id == selected_patch_id))
            self.scene.addItem(p_item)
            self._items.append(p_item)
            self._snr_patch_items.append(p_item)

        pts = [
            (rect.x, rect.y),
            (rect.x + rect.width, rect.y),
            (rect.x + rect.width, rect.y + rect.height),
            (rect.x, rect.y + rect.height),
        ]
        for idx, (cx, cy) in enumerate(pts):
            h = _DraggableCornerHandle(
                idx, cx, cy, self._handle_snr_corner_moved, radius=7.0, color=c
            )
            self.scene.addItem(h)
            self._items.append(h)
            self._snr_handles.append(h)

    def refresh_snr_patches(self, selected_patch_id: int | None = None) -> None:
        if self._snr_roi is None:
            return
        if selected_patch_id is not None:
            self._selected_snr_patch_id = selected_patch_id
        rect = self._snr_roi.bounding_rect()
        if self._snr_box is not None:
            self._snr_box.sync_geometry_silent(rect.x, rect.y, rect.width, rect.height)
        pts = [
            (rect.x, rect.y),
            (rect.x + rect.width, rect.y),
            (rect.x + rect.width, rect.y + rect.height),
            (rect.x, rect.y + rect.height),
        ]
        if len(self._snr_handles) == 4:
            for handle, (hx, hy) in zip(self._snr_handles, pts, strict=True):
                handle.set_position_silent(hx, hy)
        for item, patch in zip(self._snr_patch_items, self._snr_roi.patches, strict=True):
            item.sync_from_patch(patch, selected=(patch.patch_id == self._selected_snr_patch_id))

    def _handle_snr_box_moved(self, new_x: float, new_y: float) -> None:
        if self._snr_roi is None:
            return
        rect = self._snr_roi.bounding_rect()
        self._snr_roi.set_rect(RectROI(new_x, new_y, rect.width, rect.height), respect_overrides=True)
        self.refresh_snr_patches()
        if self._on_snr_changed is not None:
            self._on_snr_changed(self._snr_roi)

    def _handle_snr_corner_moved(self, index: int, x: float, y: float) -> None:
        if self._snr_roi is None or len(self._snr_handles) < 4:
            return
        opposite_idx = (index + 2) % 4
        opp = self._snr_handles[opposite_idx].pos()
        x0, x1 = min(x, float(opp.x())), max(x, float(opp.x()))
        y0, y1 = min(y, float(opp.y())), max(y, float(opp.y()))
        new_w = max(24.0, x1 - x0)
        new_h = max(12.0, y1 - y0)
        self._snr_roi.set_rect(RectROI(x0, y0, new_w, new_h), respect_overrides=True)
        self.refresh_snr_patches()
        if self._on_snr_changed is not None:
            self._on_snr_changed(self._snr_roi)

    def _handle_snr_patch_selected(self, patch_id: int) -> None:
        self._selected_snr_patch_id = patch_id
        self.refresh_snr_patches(selected_patch_id=patch_id)
        if self._on_snr_patch_selected is not None:
            self._on_snr_patch_selected(patch_id)

    def _handle_snr_patch_moved(self, patch_id: int, cx: float, cy: float) -> None:
        if self._snr_roi is None:
            return
        self._snr_roi.set_patch(patch_id, cx=cx, cy=cy)
        self._selected_snr_patch_id = patch_id
        self.refresh_snr_patches(selected_patch_id=patch_id)
        if self._on_snr_changed is not None:
            self._on_snr_changed(self._snr_roi)
        if self._on_snr_patch_selected is not None:
            self._on_snr_patch_selected(patch_id)

    def show_distortion_roi(self, d_roi: DistortionROI) -> None:
        """Display an aspect-ratio-locked 4-corner ROI box for Distortion (%) measurement."""
        self.clear()
        self._dist_roi = d_roi
        r = d_roi.rect
        c = QColor(180, 120, 255)

        box = _DraggableRectBox(
            r.x, r.y, r.width, r.height, c, self._on_dist_box_moved
        )
        self.scene.addItem(box)
        self._items.append(box)
        self._dist_box = box

        txt = QGraphicsSimpleTextItem("Distortion(%) [鎖定比例]", box)
        txt.setBrush(QBrush(c))
        txt.setPos(4.0, -18.0)

        pts = [
            (r.x, r.y),
            (r.x + r.width, r.y),
            (r.x + r.width, r.y + r.height),
            (r.x, r.y + r.height),
        ]
        for idx, (hx, hy) in enumerate(pts):
            h = _DraggableCornerHandle(
                idx, hx, hy, self._on_dist_handle_moved, radius=7.0, color=c
            )
            self.scene.addItem(h)
            self._items.append(h)
            self._dist_handles.append(h)

    def _sync_dist_handles(self, r: RectROI) -> None:
        pts = [
            (r.x, r.y),
            (r.x + r.width, r.y),
            (r.x + r.width, r.y + r.height),
            (r.x, r.y + r.height),
        ]
        for handle, (hx, hy) in zip(self._dist_handles, pts, strict=True):
            handle.set_position_silent(hx, hy)

    def _on_dist_box_moved(self, new_x: float, new_y: float) -> None:
        if self._dist_roi is None or len(self._dist_handles) < 4:
            return
        r = self._dist_roi.move_to(new_x, new_y)
        self._sync_dist_handles(r)
        if self._on_distortion_changed is not None:
            self._on_distortion_changed(self._dist_roi)

    def _on_dist_handle_moved(self, index: int, x: float, y: float) -> None:
        if self._dist_roi is None or self._dist_box is None or len(self._dist_handles) < 4:
            return
        r = self._dist_roi.resize_from_corner(index, x, y)
        self._dist_box.sync_geometry_silent(r.x, r.y, r.width, r.height)
        self._sync_dist_handles(r)
        if self._on_distortion_changed is not None:
            self._on_distortion_changed(self._dist_roi)

    def show_multi_sfr_roi(self, multi_sfr: MultiSFRROI) -> None:
        """Display 1..10 numbered, color-coded, movable & stretchable MTF (SFR) boxes."""
        self.clear()
        self._multi_sfr = multi_sfr

        font = QFont()
        font.setPointSize(10)
        font.setBold(True)

        for box_data in multi_sfr.boxes:
            rid = box_data.roi_id
            r = box_data.rect
            c = QColor(SFR_ROI_COLORS[(rid - 1) % len(SFR_ROI_COLORS)])

            box = _DraggableRectBox(
                r.x,
                r.y,
                r.width,
                r.height,
                c,
                lambda nx, ny, _rid=rid: self._on_sfr_box_moved(_rid, nx, ny),
            )
            self.scene.addItem(box)
            self._items.append(box)
            self._sfr_boxes[rid] = box

            txt = QGraphicsSimpleTextItem(f"#{rid}", box)
            txt.setFont(font)
            txt.setBrush(QBrush(c))
            txt.setPos(4.0, 2.0)

            pts = [
                (r.x, r.y),
                (r.x + r.width, r.y),
                (r.x + r.width, r.y + r.height),
                (r.x, r.y + r.height),
            ]
            handles: list[_DraggableCornerHandle] = []
            for idx, (hx, hy) in enumerate(pts):
                h = _DraggableCornerHandle(
                    idx,
                    hx,
                    hy,
                    lambda cidx, cx, cy, _rid=rid: self._on_sfr_handle_moved(_rid, cidx, cx, cy),
                    radius=6.0,
                    color=c,
                )
                self.scene.addItem(h)
                self._items.append(h)
                handles.append(h)
            self._sfr_handles[rid] = handles

    def _on_sfr_box_moved(self, roi_id: int, new_x: float, new_y: float) -> None:
        if self._multi_sfr is None:
            return
        handles = self._sfr_handles.get(roi_id, [])
        if len(handles) < 4:
            return
        target_box = next((b for b in self._multi_sfr.boxes if b.roi_id == roi_id), None)
        if target_box is None:
            return
        w, h = target_box.rect.width, target_box.rect.height
        self._multi_sfr.update_box(roi_id, RectROI(new_x, new_y, w, h))
        pts = [
            (new_x, new_y),
            (new_x + w, new_y),
            (new_x + w, new_y + h),
            (new_x, new_y + h),
        ]
        for handle, (hx, hy) in zip(handles, pts, strict=True):
            handle.set_position_silent(hx, hy)
        if self._on_sfr_changed is not None:
            self._on_sfr_changed(self._multi_sfr)

    def _on_sfr_handle_moved(self, roi_id: int, index: int, x: float, y: float) -> None:
        if self._multi_sfr is None:
            return
        box = self._sfr_boxes.get(roi_id)
        handles = self._sfr_handles.get(roi_id, [])
        if box is None or len(handles) < 4:
            return
        opposite_idx = (index + 2) % 4
        opp = handles[opposite_idx].pos()
        x0, x1 = min(x, float(opp.x())), max(x, float(opp.x()))
        y0, y1 = min(y, float(opp.y())), max(y, float(opp.y()))
        new_w = max(8.0, x1 - x0)
        new_h = max(8.0, y1 - y0)

        self._multi_sfr.update_box(roi_id, RectROI(x0, y0, new_w, new_h))
        box.sync_geometry_silent(x0, y0, new_w, new_h)

        pts = [
            (x0, y0),
            (x0 + new_w, y0),
            (x0 + new_w, y0 + new_h),
            (x0, y0 + new_h),
        ]
        for i, (handle, (hx, hy)) in enumerate(zip(handles, pts, strict=True)):
            if i != index:
                handle.set_position_silent(hx, hy)
        if self._on_sfr_changed is not None:
            self._on_sfr_changed(self._multi_sfr)
