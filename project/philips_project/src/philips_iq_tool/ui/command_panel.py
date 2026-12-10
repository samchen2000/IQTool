"""Command menu panel with '說明 / 常用範例', CCM 3x3 editor, and quick example insertion."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from philips_iq_tool.core.commands import (
    COMMAND_CATALOG,
    CommandSpec,
    format_iq_ccm_command,
)

_DEFAULT_IDENTITY_CCM: tuple[float, ...] = (
    1.0,
    0.0,
    0.0,
    0.0,
    1.0,
    0.0,
    0.0,
    0.0,
    1.0,
)


class CommandPanelWidget(QWidget):
    """Command selector menu with live help text ('說明 / 常用範例') and quick examples."""

    command_selected = Signal(str)
    example_selected = Signal(str)
    example_send_requested = Signal(str)
    ccm_query_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._commands: tuple[CommandSpec, ...] = COMMAND_CATALOG
        self.ccm_inputs: list[QLineEdit] = []
        self._setup_ui()
        self._populate_commands()

    def _setup_ui(self) -> None:
        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)

        group = QGroupBox("Command 指令菜單與說明 / 常用範例")
        layout = QVBoxLayout(group)
        layout.setSpacing(6)

        # Command dropdown row
        menu_row = QHBoxLayout()
        menu_row.addWidget(QLabel("選擇指令："))
        self.command_combo = QComboBox()
        self.command_combo.setMinimumWidth(220)
        self.command_combo.currentIndexChanged.connect(self._on_command_changed)
        menu_row.addWidget(self.command_combo, stretch=1)
        layout.addLayout(menu_row)

        # CCM 3x3 interactive matrix editor (shown only when `iq_ccm` is selected)
        self.ccm_editor_group = QGroupBox("CCM 3×3 矩陣參數編輯（由序列埠 IQ_CCM 自動載入）")
        ccm_layout = QVBoxLayout(self.ccm_editor_group)
        ccm_layout.setSpacing(6)

        self.ccm_status_label = QLabel("尚未讀取序列埠回傳，以下為預設單位矩陣：")
        self.ccm_status_label.setStyleSheet("color: #a6adc8; font-weight: normal;")
        ccm_layout.addWidget(self.ccm_status_label)

        grid = QGridLayout()
        grid.setSpacing(4)
        for col in range(3):
            col_lbl = QLabel(f"Col {col}")
            col_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            grid.addWidget(col_lbl, 0, col + 1)

        for row in range(3):
            row_lbl = QLabel(f"Row {row}")
            grid.addWidget(row_lbl, row + 1, 0)
            for col in range(3):
                idx = row * 3 + col
                edit = QLineEdit(f"{_DEFAULT_IDENTITY_CCM[idx]:.3f}")
                edit.setAlignment(Qt.AlignmentFlag.AlignRight)
                edit.setPlaceholderText(f"m[{row}][{col}]")
                self.ccm_inputs.append(edit)
                grid.addWidget(edit, row + 1, col + 1)
        ccm_layout.addLayout(grid)

        ccm_btn_row = QHBoxLayout()
        self.ccm_refresh_btn = QPushButton("重新查詢 iq_ccm")
        self.ccm_refresh_btn.clicked.connect(self.ccm_query_requested.emit)
        self.ccm_confirm_btn = QPushButton("確認帶入快速範例")
        self.ccm_confirm_btn.clicked.connect(self.apply_ccm_inputs_to_examples)
        ccm_btn_row.addWidget(self.ccm_refresh_btn)
        ccm_btn_row.addStretch()
        ccm_btn_row.addWidget(self.ccm_confirm_btn)
        ccm_layout.addLayout(ccm_btn_row)

        self.ccm_editor_group.setVisible(False)
        layout.addWidget(self.ccm_editor_group)

        # Description / examples text box
        layout.addWidget(QLabel("說明 / 常用範例："))
        self.help_text = QPlainTextEdit()
        self.help_text.setReadOnly(True)
        self.help_text.setMinimumHeight(110)
        self.help_text.setObjectName("commandHelpBox")
        layout.addWidget(self.help_text, stretch=2)

        # Quick clickable example list
        ex_header = QHBoxLayout()
        ex_header.addWidget(QLabel("快速範例（單擊帶入輸入框，雙擊直接發送）："))
        ex_header.addStretch()
        self.insert_btn = QPushButton("帶入輸入框")
        self.insert_btn.clicked.connect(self._on_insert_clicked)
        self.send_ex_btn = QPushButton("直接發送範例")
        self.send_ex_btn.clicked.connect(self._on_send_example_clicked)
        ex_header.addWidget(self.insert_btn)
        ex_header.addWidget(self.send_ex_btn)
        layout.addLayout(ex_header)

        self.examples_list = QListWidget()
        self.examples_list.setMaximumHeight(96)
        self.examples_list.itemClicked.connect(self._on_example_clicked)
        self.examples_list.itemDoubleClicked.connect(self._on_example_double_clicked)
        layout.addWidget(self.examples_list, stretch=1)

        root_layout.addWidget(group)

    def _populate_commands(self) -> None:
        self.command_combo.blockSignals(True)
        self.command_combo.clear()
        for spec in self._commands:
            label = f"{spec.key}  [{spec.category}]"
            self.command_combo.addItem(label, userData=spec)
        self.command_combo.blockSignals(False)
        if self._commands:
            self.command_combo.setCurrentIndex(0)
            self._on_command_changed(0)

    def current_command(self) -> CommandSpec | None:
        data = self.command_combo.currentData()
        return data if isinstance(data, CommandSpec) else None

    def select_command_by_key(self, key: str) -> bool:
        """Programmatically select a command by its key."""
        for i in range(self.command_combo.count()):
            spec = self.command_combo.itemData(i)
            if isinstance(spec, CommandSpec) and spec.key == key:
                self.command_combo.setCurrentIndex(i)
                return True
        return False

    def set_ccm_matrix(self, values: Sequence[float]) -> None:
        """Populate the 9 CCM input boxes with parsed floating-point values."""
        if len(values) != 9:
            return
        for edit, val in zip(self.ccm_inputs, values, strict=True):
            edit.setText(f"{float(val):.3f}")
        self.ccm_status_label.setText(
            "已從序列埠讀取 IQ_CCM 數值，可修改後按「確認帶入快速範例」："
        )
        self.ccm_status_label.setStyleSheet("color: #a6e3a1; font-weight: normal;")

    def apply_ccm_inputs_to_examples(self) -> str | None:
        """Validate the 9 CCM inputs and insert `iq_ccm <v0> ... <v8>` into the quick examples."""
        parsed: list[float] = []
        for idx, edit in enumerate(self.ccm_inputs):
            raw = edit.text().strip()
            try:
                parsed.append(float(raw))
            except ValueError:
                row, col = divmod(idx, 3)
                QMessageBox.warning(
                    self,
                    "數值格式錯誤",
                    f"CCM 矩陣 Row {row}, Col {col} 的輸入「{raw}」不是有效的浮點數。",
                )
                edit.setFocus()
                edit.selectAll()
                return None

        try:
            cmd = format_iq_ccm_command(parsed)
        except ValueError as exc:
            QMessageBox.warning(self, "數值錯誤", str(exc))
            return None

        # Avoid duplicate entry at top; insert or move to row 0 and select it
        for i in range(self.examples_list.count()):
            existing = self.examples_list.item(i)
            if existing is not None and existing.text() == cmd:
                self.examples_list.setCurrentRow(i)
                return cmd

        item = QListWidgetItem(cmd)
        item.setData(Qt.ItemDataRole.UserRole, cmd)
        self.examples_list.insertItem(0, item)
        self.examples_list.setCurrentRow(0)
        return cmd

    def _on_command_changed(self, index: int) -> None:
        spec = self.command_combo.itemData(index)
        if not isinstance(spec, CommandSpec):
            self.help_text.clear()
            self.examples_list.clear()
            self.ccm_editor_group.setVisible(False)
            return

        is_ccm = spec.key == "iq_ccm"
        self.ccm_editor_group.setVisible(is_ccm)
        if is_ccm:
            self.ccm_status_label.setText("等待序列埠回傳 IQ_CCM 數值（或可直接手動編輯）：")
            self.ccm_status_label.setStyleSheet("color: #a6adc8; font-weight: normal;")

        self.help_text.setPlainText(spec.format_help_text())
        self.examples_list.clear()
        for ex in spec.examples:
            item = QListWidgetItem(ex)
            item.setData(Qt.ItemDataRole.UserRole, ex)
            self.examples_list.addItem(item)
        if self.examples_list.count() > 0:
            self.examples_list.setCurrentRow(0)

        self.command_selected.emit(spec.key)

    def _selected_example_text(self) -> str:
        item = self.examples_list.currentItem()
        if item is not None:
            return str(item.data(Qt.ItemDataRole.UserRole) or item.text())
        spec = self.current_command()
        if spec and spec.examples:
            return spec.examples[0]
        return ""

    def _on_example_clicked(self, item: QListWidgetItem) -> None:
        text = str(item.data(Qt.ItemDataRole.UserRole) or item.text())
        if text:
            self.example_selected.emit(text)

    def _on_example_double_clicked(self, item: QListWidgetItem) -> None:
        text = str(item.data(Qt.ItemDataRole.UserRole) or item.text())
        if text:
            self.example_send_requested.emit(text)

    def _on_insert_clicked(self) -> None:
        text = self._selected_example_text()
        if text:
            self.example_selected.emit(text)

    def _on_send_example_clicked(self) -> None:
        text = self._selected_example_text()
        if text:
            self.example_send_requested.emit(text)
