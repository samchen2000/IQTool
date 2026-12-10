"""UVC Camera discovery and frame capture service (pure Python, no PySide6)."""

from __future__ import annotations

import platform
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

import cv2
import numpy as np

COMMON_RESOLUTIONS: tuple[tuple[str, tuple[int, int] | None], ...] = (
    ("預設解析度", None),
    ("540 × 540", (540, 540)),
    ("640 × 480", (640, 480)),
    ("768 × 768", (768, 768)),
    ("960 × 540", (960, 540)),
    ("1080 × 1080", (1080, 1080)),
    ("1280 × 720 (HD)", (1280, 720)),
    ("1920 × 1080 (Full HD)", (1920, 1080)),
)


@dataclass(frozen=True)
class CameraDeviceInfo:
    """Metadata for a detected UVC camera."""

    index: int
    name: str

    @property
    def display_name(self) -> str:
        return f"[{self.index}] {self.name}"


class VideoCaptureLike(Protocol):
    """Minimal protocol satisfied by `cv2.VideoCapture` and test mocks."""

    def isOpened(self) -> bool: ...
    def read(self) -> tuple[bool, np.ndarray | None]: ...
    def set(self, prop_id: int, value: float) -> bool: ...
    def get(self, prop_id: int) -> float: ...
    def release(self) -> None: ...


def _default_capture_factory(index: int) -> cv2.VideoCapture:
    """Open a UVC camera, preferring DirectShow on Windows for faster UVC startup."""
    if platform.system() == "Windows":
        cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        if cap.isOpened():
            return cap
        cap.release()
    return cv2.VideoCapture(index)


def probe_cameras_opencv(
    max_index: int = 6,
    capture_factory: Callable[[int], VideoCaptureLike] | None = None,
) -> list[CameraDeviceInfo]:
    """Probe camera indices using OpenCV as a cross-platform fallback."""
    factory = capture_factory or _default_capture_factory
    devices: list[CameraDeviceInfo] = []
    for idx in range(max_index):
        cap = factory(idx)
        try:
            if cap.isOpened():
                devices.append(CameraDeviceInfo(index=idx, name=f"UVC Camera {idx}"))
        finally:
            cap.release()
    return devices


class CameraService:
    """Encapsulates OpenCV UVC camera lifecycle and BGR -> RGB frame conversion."""

    def __init__(
        self,
        capture_factory: Callable[[int], VideoCaptureLike] | None = None,
    ) -> None:
        self._capture_factory = capture_factory or _default_capture_factory
        self._cap: VideoCaptureLike | None = None
        self._camera_index: int | None = None

    @property
    def is_opened(self) -> bool:
        return self._cap is not None and bool(self._cap.isOpened())

    @property
    def camera_index(self) -> int | None:
        return self._camera_index

    def open(
        self,
        index: int,
        resolution: tuple[int, int] | None = None,
    ) -> tuple[int, int]:
        """Open UVC camera at `index`, optionally requesting `(width, height)`."""
        if index < 0:
            raise ValueError(f"無效的相機索引：{index}")

        self.close()
        cap = self._capture_factory(index)
        if not cap.isOpened():
            cap.release()
            raise RuntimeError(f"無法開啟相機 #{index}，請確認裝置已連接且未被其他程式佔用。")

        if resolution is not None:
            width, height = resolution
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, float(width))
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, float(height))

        self._cap = cap
        self._camera_index = index
        actual_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        actual_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        return actual_w, actual_h

    def read_rgb_frame(self) -> np.ndarray | None:
        """Read one frame and return a C-contiguous uint8 RGB numpy array, or None on failure."""
        if self._cap is None or not self._cap.isOpened():
            return None
        ok, frame = self._cap.read()
        if not ok or frame is None or frame.size == 0:
            return None

        if frame.ndim == 2:
            rgb = cv2.cvtColor(frame, cv2.COLOR_GRAY2RGB)
        elif frame.shape[2] == 4:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGRA2RGB)
        else:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        return np.ascontiguousarray(rgb, dtype=np.uint8)

    def close(self) -> None:
        """Release the active camera handle."""
        cap = self._cap
        self._cap = None
        self._camera_index = None
        if cap is not None:
            try:
                cap.release()
            except Exception:
                pass
