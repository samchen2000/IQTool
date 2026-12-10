"""Unit tests for CameraService using a mock OpenCV VideoCapture."""

from __future__ import annotations

import cv2
import numpy as np
import pytest

from philips_iq_tool.core.camera_service import (
    COMMON_RESOLUTIONS,
    CameraService,
    probe_cameras_opencv,
)


class FakeCapture:
    def __init__(self, index: int, opened: bool = True) -> None:
        self.index = index
        self._opened = opened
        self.props: dict[int, float] = {
            cv2.CAP_PROP_FRAME_WIDTH: 640.0,
            cv2.CAP_PROP_FRAME_HEIGHT: 480.0,
        }
        # Solid BGR blue frame: B=255, G=0, R=0 -> RGB should be (0, 0, 255)
        self.frame = np.zeros((48, 64, 3), dtype=np.uint8)
        self.frame[:, :, 0] = 255

    def isOpened(self) -> bool:
        return self._opened

    def set(self, prop_id: int, value: float) -> bool:
        self.props[prop_id] = value
        return True

    def get(self, prop_id: int) -> float:
        return self.props.get(prop_id, 0.0)

    def read(self) -> tuple[bool, np.ndarray | None]:
        if not self._opened:
            return False, None
        return True, self.frame.copy()

    def release(self) -> None:
        self._opened = False


def test_camera_open_read_rgb_and_close() -> None:
    svc = CameraService(capture_factory=lambda idx: FakeCapture(idx, opened=True))
    w, h = svc.open(0, resolution=(1280, 720))
    assert (w, h) == (1280, 720)
    assert svc.is_opened
    assert svc.camera_index == 0

    rgb = svc.read_rgb_frame()
    assert rgb is not None
    assert rgb.shape == (48, 64, 3)
    assert rgb.dtype == np.uint8
    assert rgb.flags["C_CONTIGUOUS"]
    # BGR (255, 0, 0) converted to RGB (0, 0, 255)
    assert tuple(rgb[0, 0]) == (0, 0, 255)

    svc.close()
    assert not svc.is_opened
    assert svc.read_rgb_frame() is None


def test_camera_open_failure_raises() -> None:
    svc = CameraService(capture_factory=lambda idx: FakeCapture(idx, opened=False))
    with pytest.raises(RuntimeError):
        svc.open(2)


def test_probe_cameras_opencv() -> None:
    devices = probe_cameras_opencv(
        max_index=4,
        capture_factory=lambda idx: FakeCapture(idx, opened=(idx in (0, 2))),
    )
    assert [d.index for d in devices] == [0, 2]
    assert devices[0].display_name == "[0] UVC Camera 0"


def test_common_resolutions_include_requested_sizes() -> None:
    sizes = {res for _, res in COMMON_RESOLUTIONS if res is not None}
    for required in [(960, 540), (540, 540), (1080, 1080), (768, 768)]:
        assert required in sizes
