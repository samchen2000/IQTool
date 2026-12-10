"""Serial connection toolbar and interactive terminal dialog widget."""

from __future__ import annotations

from datetime import datetime
from html import escape

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent, QTextCursor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from philips_iq_tool.app.workers import SerialReaderWorker
from philips_iq_tool.core.commands import check_command_warning
from philips_iq_tool.core.serial_service import (
    COMMON_BAUDRATES,
    DEFAULT_BAUDRATE,
    LINE_ENDINGS,
    SerialService,
    list_serial_ports,
)


class HistoryLineEdit(QLineEdit):
    """QLineEdit supporting Up/Down arrow command history navigation."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._history: list[str] = []
        self._history_idx: int = 0

    def record_history(self, command: str) -> None:
        cmd = command.strip()
        if not cmd:
            return
        if not self._history or self._history[-1] != cmd:
            self._history.append(cmd)
        self._history_idx = len(self._history)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Up and self._history:
            self._history_idx = max(0, self._history_idx - 1)
            self.setText(self._history[self._history_idx])
            event.accept()
            return
        if event.key() == Qt.Key.Key_Down and self._history:
            self._history_idx = min(len(self._history), self._history_idx + 1)
            if self._history_idx == len(self._history):
                self.clear()
            else:
                self.setText(self._history[self._history_idx])
            event.accept()
            return
        super().keyPressEvent(event)


class SerialConsoleWidget(QWidget):
    """COM port configuration + interactive serial dialog box."""

    connection_changed = Signal(bool, str)
    line_received = Signal(str)

    def __init__(
        self,
        serial_service: SerialService | None = None,
        show_connect_popup: bool = True,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._serial = serial_service or SerialService()
        self._show_connect_popup = show_connect_popup
        self._reader: SerialReaderWorker | None = None
        self._rx_buffer = ""
        self._setup_ui()
        self.refresh_ports()

    @property
    def is_connected(self) -> bool:
        return self._serial.is_connected

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        group = QGroupBox("序列埠（Serial）連線與互動對話框")
        layout = QVBoxLayout(group)
        layout.setSpacing(6)

        # Row 1: COM + Speed + Connect
        conn_row = QHBoxLayout()
        conn_row.addWidget(QLabel("COM："))
        self.port_combo = QComboBox()
        self.port_combo.setMinimumWidth(160)
        conn_row.addWidget(self.port_combo, stretch=1)

        self.refresh_btn = QPushButton("重新整理")
        self.refresh_btn.clicked.connect(self.refresh_ports)
        conn_row.addWidget(self.refresh_btn)

        conn_row.addWidget(QLabel("Speed："))
        self.baud_combo = QComboBox()
        for baud in COMMON_BAUDRATES:
            self.baud_combo.addItem(str(baud), userData=baud)
        default_idx = self.baud_combo.findData(DEFAULT_BAUDRATE)
        if default_idx >= 0:
            self.baud_combo.setCurrentIndex(default_idx)
        conn_row.addWidget(self.baud_combo)

        self.connect_btn = QPushButton("連線")
        self.connect_btn.setMinimumWidth(76)
        self.connect_btn.clicked.connect(self.toggle_connection)
        conn_row.addWidget(self.connect_btn)
        layout.addLayout(conn_row)

        # Row 2: Status indicator + log options
        opt_row = QHBoxLayout()
        self.status_label = QLabel("● 未連線")
        self.status_label.setStyleSheet("color: #f38ba8; font-weight: bold;")
        opt_row.addWidget(self.status_label)
        opt_row.addStretch()

        self.timestamp_cb = QCheckBox("時間戳記")
        self.timestamp_cb.setChecked(True)
        opt_row.addWidget(self.timestamp_cb)

        self.autoscroll_cb = QCheckBox("自動捲動")
        self.autoscroll_cb.setChecked(True)
        opt_row.addWidget(self.autoscroll_cb)

        self.clear_btn = QPushButton("清除")
        self.clear_btn.clicked.connect(self.clear_console)
        opt_row.addWidget(self.clear_btn)

        self.export_btn = QPushButton("匯出 Log")
        self.export_btn.clicked.connect(self.export_log)
        opt_row.addWidget(self.export_btn)
        layout.addLayout(opt_row)

        # Row 3: Interactive terminal output dialog
        self.console_output = QPlainTextEdit()
        self.console_output.setReadOnly(True)
        self.console_output.setObjectName("serialConsoleOutput")
        self.console_output.setPlaceholderText(
            "連線至 COM 埠後，此處會顯示開發板回傳訊息與互動指令紀錄..."
        )
        layout.addWidget(self.console_output, stretch=1)

        # Row 4: Interactive input bar
        input_row = QHBoxLayout()
        self.command_input = HistoryLineEdit()
        self.command_input.setPlaceholderText("輸入指令（例如 iq_status），按 Enter 發送...")
        self.command_input.returnPressed.connect(self.send_current_input)
        input_row.addWidget(self.command_input, stretch=1)

        self.line_ending_combo = QComboBox()
        for label, value in LINE_ENDINGS.items():
            self.line_ending_combo.addItem(label, userData=value)
        input_row.addWidget(self.line_ending_combo)

        self.send_btn = QPushButton("發送")
        self.send_btn.setMinimumWidth(68)
        self.send_btn.clicked.connect(self.send_current_input)
        input_row.addWidget(self.send_btn)
        layout.addLayout(input_row)

        root.addWidget(group)

    def refresh_ports(self) -> None:
        """Scan currently active/available COM ports and populate the dropdown."""
        previous = self.port_combo.currentData()
        self.port_combo.clear()
        ports = list_serial_ports()
        if not ports:
            self.port_combo.addItem("（未偵測到可用 COM 埠）", userData="")
            return
        for info in ports:
            self.port_combo.addItem(info.display_name, userData=info.device)
        if previous:
            idx = self.port_combo.findData(previous)
            if idx >= 0:
                self.port_combo.setCurrentIndex(idx)

    def set_input_text(self, text: str) -> None:
        """Fill the interactive command input box and focus it."""
        self.command_input.setText(text)
        self.command_input.setFocus()
        self.command_input.setCursorPosition(len(text))

    def toggle_connection(self) -> None:
        if self._serial.is_connected:
            self.disconnect_serial()
        else:
            self.connect_serial()

    def connect_serial(self) -> bool:
        """Connect to the selected COM port and baudrate."""
        port = str(self.port_combo.currentData() or "")
        baudrate = int(self.baud_combo.currentData() or DEFAULT_BAUDRATE)
        if not port:
            self.append_message("SYS", "請先選擇可用的 COM 埠（可點擊「重新整理」掃描）。")
            return False

        try:
            success_msg = self._serial.connect(port=port, baudrate=baudrate)
        except Exception as exc:
            self.append_message("ERR", f"連線失敗：{exc}")
            if self._show_connect_popup:
                QMessageBox.warning(self, "序列埠連線失敗", str(exc))
            return False

        self._start_reader()
        self._update_connected_ui(True, f"{port} @ {baudrate}")
        self.append_message("SYS", success_msg)
        self.connection_changed.emit(True, success_msg)

        if self._show_connect_popup:
            QMessageBox.information(self, "連線成功", success_msg)
        return True

    def disconnect_serial(self) -> None:
        """Stop background reader and close the serial port."""
        self._stop_reader()
        was_connected = self._serial.is_connected
        port = self._serial.port
        self._serial.disconnect()
        self._rx_buffer = ""
        self._update_connected_ui(False, "")
        if was_connected:
            msg = f"已中斷序列埠連線：{port}"
            self.append_message("SYS", msg)
            self.connection_changed.emit(False, msg)

    def _start_reader(self) -> None:
        self._stop_reader()
        self._reader = SerialReaderWorker(self._serial, parent=self)
        self._reader.data_received.connect(self._on_data_received)
        self._reader.error_occurred.connect(self._on_reader_error)
        self._reader.start()

    def _stop_reader(self) -> None:
        if self._reader is not None:
            self._reader.stop()
            self._reader.wait(1000)
            self._reader = None

    def _update_connected_ui(self, connected: bool, detail: str) -> None:
        self.port_combo.setEnabled(not connected)
        self.baud_combo.setEnabled(not connected)
        self.refresh_btn.setEnabled(not connected)
        if connected:
            self.connect_btn.setText("斷線")
            self.status_label.setText(f"● 已連線 ({detail})")
            self.status_label.setStyleSheet("color: #a6e3a1; font-weight: bold;")
        else:
            self.connect_btn.setText("連線")
            self.status_label.setText("● 未連線")
            self.status_label.setStyleSheet("color: #f38ba8; font-weight: bold;")

    def send_current_input(self) -> None:
        text = self.command_input.text().strip()
        if not text:
            return
        if self.send_command_text(text):
            self.command_input.record_history(text)
            self.command_input.clear()

    def send_command_text(self, text: str) -> bool:
        """Send a command string over serial, with safety guard for risky commands."""
        cmd = text.strip()
        if not cmd:
            return False

        warning = check_command_warning(cmd)
        if warning is not None:
            answer = QMessageBox.warning(
                self,
                "危險指令警告",
                warning,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                self.append_message("SYS", f"已取消發送危險指令：{cmd}")
                return False

        if not self._serial.is_connected:
            self.append_message("ERR", f"尚未連線序列埠，無法發送：{cmd}")
            return False

        line_ending = str(self.line_ending_combo.currentData() or "")
        try:
            self._serial.send_command(cmd, line_ending=line_ending)
        except Exception as exc:
            self.append_message("ERR", f"發送失敗：{exc}")
            return False

        self.append_message("TX", cmd)
        return True

    def _on_data_received(self, chunk: str) -> None:
        self._rx_buffer += chunk.replace("\r\n", "\n").replace("\r", "\n")
        while "\n" in self._rx_buffer:
            line, self._rx_buffer = self._rx_buffer.split("\n", 1)
            if line:
                self.append_message("RX", line)
                self.line_received.emit(line)
        # Flush prompt-like fragments without trailing newline (e.g. "esp32> ")
        if self._rx_buffer and self._rx_buffer.endswith(("> ", "$ ", "# ", ": ")):
            fragment = self._rx_buffer
            self._rx_buffer = ""
            self.append_message("RX", fragment)
            self.line_received.emit(fragment)

    def _on_reader_error(self, error_msg: str) -> None:
        self.append_message("ERR", error_msg)
        self.disconnect_serial()

    def append_message(self, kind: str, message: str) -> None:
        """Append a styled line to the interactive console output."""
        color_map = {
            "TX": "#89b4fa",
            "RX": "#cdd6f4",
            "SYS": "#a6e3a1",
            "ERR": "#f38ba8",
        }
        color = color_map.get(kind, "#cdd6f4")
        prefix = ""
        if self.timestamp_cb.isChecked():
            ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
            prefix = f"<span style='color:#6c7086'>[{ts}]</span> "
        tag = f"<span style='color:{color}; font-weight:bold'>[{kind}]</span> "
        body = f"<span style='color:{color}'>{escape(message)}</span>"
        self.console_output.appendHtml(f"{prefix}{tag}{body}")

        if self.autoscroll_cb.isChecked():
            cursor = self.console_output.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.End)
            self.console_output.setTextCursor(cursor)

    def clear_console(self) -> None:
        self.console_output.clear()

    def export_log(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "匯出序列埠 Log",
            f"serial_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            "Text Files (*.txt);;All Files (*)",
        )
        if not path:
            return
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(self.console_output.toPlainText())
        self.append_message("SYS", f"已匯出 Log 至：{path}")

    def shutdown(self) -> None:
        """Release serial resources cleanly on window close."""
        self.disconnect_serial()
