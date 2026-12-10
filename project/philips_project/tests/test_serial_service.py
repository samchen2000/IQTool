"""Unit tests for SerialService using an in-memory mock serial port."""

from __future__ import annotations

import pytest

from philips_iq_tool.core.serial_service import (
    COMMON_BAUDRATES,
    DEFAULT_BAUDRATE,
    SerialPortInfo,
    SerialService,
)


class FakeSerial:
    def __init__(
        self,
        port: str,
        baudrate: int,
        timeout: float = 0.1,
        write_timeout: float = 1.0,
    ) -> None:
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.write_timeout = write_timeout
        self.is_open = True
        self.tx_buffer = bytearray()
        self.rx_buffer = bytearray()
        self.flushed = False

    @property
    def in_waiting(self) -> int:
        return len(self.rx_buffer)

    def write(self, data: bytes) -> int:
        self.tx_buffer.extend(data)
        return len(data)

    def flush(self) -> None:
        self.flushed = True

    def read(self, size: int = 1) -> bytes:
        chunk = bytes(self.rx_buffer[:size])
        del self.rx_buffer[:size]
        return chunk

    def close(self) -> None:
        self.is_open = False


def test_connect_send_read_disconnect() -> None:
    created: list[FakeSerial] = []

    def factory(**kwargs) -> FakeSerial:
        inst = FakeSerial(**kwargs)
        created.append(inst)
        return inst

    svc = SerialService(serial_factory=factory)
    assert not svc.is_connected

    msg = svc.connect("COM5", 115200)
    assert svc.is_connected
    assert "COM5" in msg
    assert "115200" in msg
    assert "連線成功" in msg

    written = svc.send_command("iq_status", line_ending="\r\n")
    assert written == len(b"iq_status\r\n")
    assert created[0].tx_buffer == b"iq_status\r\n"
    assert created[0].flushed

    # Simulate device response including invalid UTF-8 byte
    created[0].rx_buffer.extend(b"OK: agc=1\xff\n")
    rx = svc.read_available()
    assert "OK: agc=1" in rx
    assert "\ufffd" in rx

    svc.disconnect()
    assert not svc.is_connected
    assert not created[0].is_open


def test_send_without_connection_raises() -> None:
    svc = SerialService(serial_factory=FakeSerial)
    with pytest.raises(ConnectionError):
        svc.send_command("iq_status")


def test_connect_validation() -> None:
    svc = SerialService(serial_factory=FakeSerial)
    with pytest.raises(ValueError):
        svc.connect("", 115200)
    with pytest.raises(ValueError):
        svc.connect("COM1", 0)


def test_common_baudrates_include_default() -> None:
    assert DEFAULT_BAUDRATE in COMMON_BAUDRATES
    assert 9600 in COMMON_BAUDRATES
    assert 115200 in COMMON_BAUDRATES


def test_serial_port_info_display_name() -> None:
    assert SerialPortInfo("COM3", "USB Serial Port").display_name == "COM3 - USB Serial Port"
    assert SerialPortInfo("COM4", "n/a").display_name == "COM4"
