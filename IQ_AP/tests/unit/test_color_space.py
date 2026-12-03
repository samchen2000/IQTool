"""Unit tests for IEC 61966-2-1 color space conversions and Delta E."""

from __future__ import annotations

import numpy as np

from iq_ap.core.color_space import (
    delta_e_76,
    delta_e_2000,
    ensure_transfer,
    linear_to_srgb,
    srgb_to_lab,
    srgb_to_linear,
)
from iq_ap.core.image_buffer import ImageBuffer


def test_srgb_linear_roundtrip_accuracy() -> None:
    vals = np.linspace(0.0, 1.0, 1001, dtype=np.float32)
    lin = srgb_to_linear(vals)
    rec = linear_to_srgb(lin)
    assert np.max(np.abs(rec - vals)) < 1e-6


def test_srgb_linear_boundaries_and_negative_protection() -> None:
    vals = np.array([-0.5, 0.0, 0.04045, 0.5, 1.0, 1.5], dtype=np.float32)
    lin = srgb_to_linear(vals)
    assert np.all(np.isfinite(lin))
    assert lin[0] == 0.0
    assert lin[1] == 0.0
    assert np.isclose(lin[4], 1.0, atol=1e-6)
    assert lin[5] > 1.0

    rec = linear_to_srgb(lin)
    assert np.all(np.isfinite(rec))
    assert np.isclose(rec[3], 0.5, atol=1e-6)
    assert np.isclose(rec[5], 1.5, atol=1e-5)


def test_ensure_transfer_non_mutating() -> None:
    arr = np.full((8, 8, 3), 0.5, dtype=np.float32)
    buf = ImageBuffer(data=arr, transfer="sRGB")
    lin_buf = ensure_transfer(buf, "LINEAR")
    assert buf.transfer == "sRGB"
    assert lin_buf.transfer == "LINEAR"
    assert np.isclose(buf.data[0, 0, 0], 0.5)
    assert lin_buf.data[0, 0, 0] < 0.25  # 0.5 sRGB ~ 0.214 linear

    back = ensure_transfer(lin_buf, "sRGB")
    assert back.transfer == "sRGB"
    assert np.allclose(back.data, buf.data, atol=1e-6)


def test_delta_e_identical_colors_zero() -> None:
    rgb = np.array([[0.2, 0.5, 0.8], [0.9, 0.1, 0.3], [0.5, 0.5, 0.5]], dtype=np.float64)
    lab = srgb_to_lab(rgb)
    assert np.allclose(delta_e_76(lab, lab), 0.0, atol=1e-9)
    assert np.allclose(delta_e_2000(lab, lab), 0.0, atol=1e-9)
    # Different colors yield positive Delta E
    assert float(delta_e_2000(lab[0], lab[1])) > 10.0
