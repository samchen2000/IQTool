"""Serial port discovery and communication service (pure Python, no PySide6)."""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

import serial
from serial.tools import list_ports

COMMON_BAUDRATES: tuple[int, ...] = (
    9600,
    19200,
    38400,
    57600,
    115200,
    230400,
    460800,
    921600,
)

DEFAULT_BAUDRATE: int = 115200

LINE_ENDINGS: dict[str, str] = {
    "CRLF (\\r\\n)": "\r\n",
    "LF (\\n)": "\n",
    "CR (\\r)": "\r",
    "無 (None)": "",
}


@dataclass(frozen=True)
class SerialPortInfo:
    """Metadata for an available serial COM port."""

    device: str
    description: str
    hwid: str = ""

    @property
    def display_name(self) -> str:
        if self.description and self.description.lower() != "n/a":
            return f"{self.device} - {self.description}"
        return self.device


class SerialLike(Protocol):
    """Minimal protocol satisfied by `serial.Serial` and test mocks."""

    is_open: bool
    in_waiting: int

    def write(self, data: bytes) -> int | None: ...
    def flush(self) -> None: ...
    def read(self, size: int = 1) -> bytes: ...
    def close(self) -> None: ...


def list_serial_ports() -> list[SerialPortInfo]:
    """Return sorted list of currently available serial ports on the system."""
    ports: list[SerialPortInfo] = []
    for port in list_ports.comports():
        ports.append(
            SerialPortInfo(
                device=port.device,
                description=port.description or "",
                hwid=port.hwid or "",
            )
        )
    ports.sort(key=lambda p: p.device)
    return ports


class SerialService:
    """Thread-safe wrapper around `pyserial` for interactive terminal debugging."""

    def __init__(
        self,
        serial_factory: Callable[..., SerialLike] | None = None,
    ) -> None:
        self._serial_factory: Callable[..., SerialLike] = serial_factory or serial.Serial
        self._conn: SerialLike | None = None
        self._port: str = ""
        self._baudrate: int = DEFAULT_BAUDRATE
        self._lock = threading.Lock()

    @property
    def is_connected(self) -> bool:
        with self._lock:
            return self._conn is not None and bool(self._conn.is_open)

    @property
    def port(self) -> str:
        return self._port

    @property
    def baudrate(self) -> int:
        return self._baudrate

    def connect(
        self,
        port: str,
        baudrate: int = DEFAULT_BAUDRATE,
        timeout: float = 0.1,
        write_timeout: float = 1.0,
    ) -> str:
        """Open the serial port and return a human-readable connection success message."""
        if not port or not port.strip():
            raise ValueError("請先選擇有效的 COM 埠。")
        if baudrate <= 0:
            raise ValueError(f"無效的 Baud Rate：{baudrate}")

        self.disconnect()
        conn = self._serial_factory(
            port=port.strip(),
            baudrate=baudrate,
            timeout=timeout,
            write_timeout=write_timeout,
        )
        with self._lock:
            self._conn = conn
            self._port = port.strip()
            self._baudrate = baudrate

        return f"序列埠連線成功：{self._port} ({self._baudrate} bps)"

    def disconnect(self) -> None:
        """Safely close the active serial port if open."""
        with self._lock:
            conn = self._conn
            self._conn = None
        if conn is not None:
            try:
                if conn.is_open:
                    conn.close()
            except Exception:
                pass

    def send_command(self, text: str, line_ending: str = "\r\n") -> int:
        """Encode and transmit a command string over the open serial connection."""
        payload = f"{text}{line_ending}".encode()
        with self._lock:
            if self._conn is None or not self._conn.is_open:
                raise ConnectionError("序列埠尚未連線，無法發送指令。")
            written = self._conn.write(payload)
            self._conn.flush()
            return int(written) if written is not None else len(payload)

    def read_available(self, max_bytes: int = 4096) -> str:
        """Read available bytes (or wait up to timeout) and decode as UTF-8 safely."""
        with self._lock:
            conn: Any = self._conn
        if conn is None or not conn.is_open:
            return ""
        waiting = getattr(conn, "in_waiting", 0)
        chunk_size = min(max(int(waiting), 1), max_bytes)
        raw = conn.read(chunk_size)
        if not raw:
            return ""
        return raw.decode("utf-8", errors="replace")
