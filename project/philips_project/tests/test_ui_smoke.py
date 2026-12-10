"""PySide6 UI smoke & interaction tests using pytest-qt and mocked hardware."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

from philips_iq_tool.core.camera_service import CameraService
from philips_iq_tool.core.serial_service import SerialService
from philips_iq_tool.ui.main_window import MainWindow


class _MockSerial:
    def __init__(self, port: str, baudrate: int, **_kwargs) -> None:
        self.port = port
        self.baudrate = baudrate
        self.is_open = True
        self.written: list[bytes] = []
        self._rx = bytearray(b"IPA status: OK\r\n")

    @property
    def in_waiting(self) -> int:
        return len(self._rx)

    def write(self, data: bytes) -> int:
        self.written.append(data)
        return len(data)

    def flush(self) -> None:
        pass

    def read(self, size: int = 1) -> bytes:
        if not self._rx:
            return b""
        data = bytes(self._rx[:size])
        del self._rx[:size]
        return data

    def close(self) -> None:
        self.is_open = False


def test_main_window_command_menu_updates_help_and_inserts_example(qtbot) -> None:
    serial_svc = SerialService(serial_factory=_MockSerial)
    window = MainWindow(
        camera_service=CameraService(),
        serial_service=serial_svc,
        auto_scan_cameras=False,
        show_connect_popup=False,
    )
    qtbot.addWidget(window)

    # Select camera_light_set and verify the help box updates with 說明 / 常用範例
    assert window.command_panel.select_command_by_key("camera_light_set")
    help_content = window.command_panel.help_text.toPlainText()
    assert "camera_light_set white 50" in help_content
    assert "camera_light_set ir 100" in help_content

    # Select iq_awb and verify AWB model 1 crash warning is displayed
    assert window.command_panel.select_command_by_key("iq_awb")
    awb_help = window.command_panel.help_text.toPlainText()
    assert "rg_bg.range" in awb_help

    # Clicking "帶入輸入框" populates the serial command input
    window.command_panel.insert_btn.click()
    assert window.serial_console.command_input.text() == "iq_awb"

    window.close()


def test_serial_connect_shows_success_message_and_sends_command(qtbot) -> None:
    created: list[_MockSerial] = []

    def factory(**kwargs) -> _MockSerial:
        inst = _MockSerial(**kwargs)
        created.append(inst)
        return inst

    serial_svc = SerialService(serial_factory=factory)
    window = MainWindow(
        camera_service=CameraService(),
        serial_service=serial_svc,
        auto_scan_cameras=False,
        show_connect_popup=False,
    )
    qtbot.addWidget(window)

    # Inject a fake COM port entry into the COM dropdown
    window.serial_console.port_combo.clear()
    window.serial_console.port_combo.addItem("COM9 - Mock DevBoard", userData="COM9")
    assert window.serial_console.connect_serial()

    # Connection success message must appear in the interactive console & status label
    console_text = window.serial_console.console_output.toPlainText()
    assert "序列埠連線成功：COM9 (115200 bps)" in console_text
    assert "已連線" in window.serial_console.status_label.text()

    # Send a command interactively
    window.serial_console.set_input_text("iq_status")
    window.serial_console.send_current_input()
    assert created[0].written == [b"iq_status\r\n"]
    assert "[TX] iq_status" in window.serial_console.console_output.toPlainText()

    # Wait briefly for reader thread to deliver RX message
    qtbot.waitUntil(
        lambda: "IPA status: OK" in window.serial_console.console_output.toPlainText(),
        timeout=2000,
    )

    window.serial_console.disconnect_serial()
    assert "未連線" in window.serial_console.status_label.text()
    window.close()


def test_image_viewer_renders_frame_and_zooms(qtbot) -> None:
    window = MainWindow(
        camera_service=CameraService(),
        serial_service=SerialService(serial_factory=_MockSerial),
        auto_scan_cameras=False,
        show_connect_popup=False,
    )
    qtbot.addWidget(window)

    window.show()
    qtbot.waitExposed(window)
    arr = np.full((120, 160, 3), 128, dtype=np.uint8)
    qimg = QImage(arr.data, 160, 120, 160 * 3, QImage.Format.Format_RGB888).copy()
    window.image_viewer.set_image(qimg)

    assert window.image_viewer.has_image
    pix = window.image_viewer.current_pixmap()
    assert pix is not None and pix.width() == 160 and pix.height() == 120
    assert window.image_viewer.alignment() == Qt.AlignmentFlag.AlignCenter

    # Verify image center maps near viewport center (not stuck at top-left)
    vp_center = window.image_viewer.viewport().rect().center()
    img_center_in_vp = window.image_viewer.mapFromScene(
        window.image_viewer._pixmap_item.boundingRect().center()
    )
    assert abs(img_center_in_vp.x() - vp_center.x()) <= 2
    assert abs(img_center_in_vp.y() - vp_center.y()) <= 2

    window.image_viewer.reset_zoom()
    assert window.image_viewer.zoom_factor == 1.0
    window.close()


def test_iq_ccm_auto_query_parse_and_confirm_to_examples(qtbot) -> None:
    created: list[_MockSerial] = []

    def factory(**kwargs) -> _MockSerial:
        inst = _MockSerial(**kwargs)
        inst._rx.clear()
        created.append(inst)
        return inst

    serial_svc = SerialService(serial_factory=factory)
    window = MainWindow(
        camera_service=CameraService(),
        serial_service=serial_svc,
        auto_scan_cameras=False,
        show_connect_popup=False,
    )
    qtbot.addWidget(window)
    window.show()

    # Connect mock serial
    window.serial_console.port_combo.clear()
    window.serial_console.port_combo.addItem("COM9 - Mock DevBoard", userData="COM9")
    assert window.serial_console.connect_serial()

    # Selecting iq_ccm in dropdown must show the 9 inputs and auto-send `iq_ccm`
    assert window.command_panel.select_command_by_key("iq_ccm")
    assert window.command_panel.ccm_editor_group.isVisible()
    assert len(window.command_panel.ccm_inputs) == 9
    assert b"iq_ccm\r\n" in created[0].written

    # Simulate device returning IQ_CCM matrix line
    created[0]._rx.extend(
        b"IQ_CCM: hw=ON [[1.200, -0.100, -0.100], "
        b"[0.000, 1.000, 0.000], [0.050, -0.050, 1.000]]\r\n"
    )
    qtbot.waitUntil(
        lambda: window.command_panel.ccm_inputs[0].text() == "1.200",
        timeout=2000,
    )
    assert [e.text() for e in window.command_panel.ccm_inputs] == [
        "1.200",
        "-0.100",
        "-0.100",
        "0.000",
        "1.000",
        "0.000",
        "0.050",
        "-0.050",
        "1.000",
    ]

    # User edits one value and clicks confirm -> formatted command added to quick examples list
    window.command_panel.ccm_inputs[0].setText("2.500")
    window.command_panel.ccm_confirm_btn.click()

    expected_cmd = "iq_ccm 2.500 -0.100 -0.100 0.000 1.000 0.000 0.050 -0.050 1.000"
    assert window.command_panel.examples_list.item(0).text() == expected_cmd
    assert window.command_panel.examples_list.currentRow() == 0

    window.close()
