"""Pipeline management panel (Linear RGB toggle, ordered operator list, enable/disable, presets)."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from iq_ap.core.pipeline import PipelineConfig
from iq_ap.core.registry import OperatorRegistry


class PipelinePanel(QWidget):
    """Displays the ordered operator pipeline with Linear RGB toggle and step management."""

    step_selected = Signal(int)
    step_toggled = Signal(int, bool)
    move_requested = Signal(int, int)  # (index, delta)
    reset_step_requested = Signal(int)
    reset_all_requested = Signal()
    linear_toggled = Signal(bool)
    undo_requested = Signal()
    redo_requested = Signal()
    load_preset_requested = Signal()
    save_preset_requested = Signal()

    def __init__(self, registry: OperatorRegistry, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.registry = registry
        self._suppress = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(6)

        title = QLabel("處理管線 (Pipeline)")
        title.setStyleSheet("font-weight: bold; font-size: 13px;")
        layout.addWidget(title)

        self.linear_checkbox = QCheckBox("Linear RGB 運算 (Exposure / WB / CCM)")
        self.linear_checkbox.setToolTip(
            "開啟後，曝光、白平衡與 CCM 將自動先由 sRGB 轉換至 Linear RGB (IEC 61966-2-1) 運算"
        )
        self.linear_checkbox.toggled.connect(self._on_linear_toggled)
        layout.addWidget(self.linear_checkbox)

        self.list_widget = QListWidget()
        self.list_widget.currentRowChanged.connect(self._on_row_changed)
        self.list_widget.itemChanged.connect(self._on_item_changed)
        layout.addWidget(self.list_widget, stretch=1)

        order_row = QHBoxLayout()
        self.btn_up = QPushButton("上移")
        self.btn_down = QPushButton("下移")
        self.btn_reset_step = QPushButton("重置此項")
        self.btn_reset_all = QPushButton("全部重置")
        order_row.addWidget(self.btn_up)
        order_row.addWidget(self.btn_down)
        order_row.addWidget(self.btn_reset_step)
        order_row.addWidget(self.btn_reset_all)
        layout.addLayout(order_row)

        hist_row = QHBoxLayout()
        self.btn_undo = QPushButton("Undo")
        self.btn_redo = QPushButton("Redo")
        self.btn_load_preset = QPushButton("載入 Preset")
        self.btn_save_preset = QPushButton("儲存 Preset")
        hist_row.addWidget(self.btn_undo)
        hist_row.addWidget(self.btn_redo)
        hist_row.addWidget(self.btn_load_preset)
        hist_row.addWidget(self.btn_save_preset)
        layout.addLayout(hist_row)

        self.btn_up.clicked.connect(lambda: self._emit_move(-1))
        self.btn_down.clicked.connect(lambda: self._emit_move(1))
        self.btn_reset_step.clicked.connect(
            lambda: self.reset_step_requested.emit(self.list_widget.currentRow())
        )
        self.btn_reset_all.clicked.connect(self.reset_all_requested.emit)
        self.btn_undo.clicked.connect(self.undo_requested.emit)
        self.btn_redo.clicked.connect(self.redo_requested.emit)
        self.btn_load_preset.clicked.connect(self.load_preset_requested.emit)
        self.btn_save_preset.clicked.connect(self.save_preset_requested.emit)

    def sync_config(self, config: PipelineConfig, select_row: int | None = None) -> None:
        self._suppress = True
        prev_row = self.list_widget.currentRow()
        self.linear_checkbox.setChecked(config.linear_color_ops)
        self.list_widget.clear()

        for step in config.steps:
            op = self.registry.get(step.op_id)
            tag = " [Lin]" if (config.linear_color_ops and op.supports_linear_rgb) else ""
            item = QListWidgetItem(f"{op.display_name}{tag}")
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if step.enabled else Qt.CheckState.Unchecked)
            self.list_widget.addItem(item)

        target_row = select_row if select_row is not None else max(0, prev_row)
        if 0 <= target_row < self.list_widget.count():
            self.list_widget.setCurrentRow(target_row)
        self._suppress = False
        if self.list_widget.currentRow() >= 0:
            self.step_selected.emit(self.list_widget.currentRow())

    def _on_linear_toggled(self, checked: bool) -> None:
        if not self._suppress:
            self.linear_toggled.emit(checked)

    def _on_row_changed(self, row: int) -> None:
        if not self._suppress and row >= 0:
            self.step_selected.emit(row)

    def _on_item_changed(self, item: QListWidgetItem) -> None:
        if self._suppress:
            return
        row = self.list_widget.row(item)
        if row >= 0:
            self.step_toggled.emit(row, item.checkState() == Qt.CheckState.Checked)

    def _emit_move(self, delta: int) -> None:
        row = self.list_widget.currentRow()
        if row >= 0:
            self.move_requested.emit(row, delta)
