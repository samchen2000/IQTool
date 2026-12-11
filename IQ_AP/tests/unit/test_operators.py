"""Unit tests for all 8 MVP image adjustment operators."""

from __future__ import annotations

import numpy as np
import pytest
from tests.fixtures.synthetic import make_checkerboard, make_gradient_rgb, make_vignetted_image

from iq_ap.core.image_buffer import ImageBuffer
from iq_ap.core.registry import create_default_operator_registry


@pytest.mark.parametrize(
    "op_id",
    [
        "exposure",
        "white_balance",
        "gamma",
        "hsv",
        "sharpen",
        "denoise",
        "ccm",
        "distortion",
        "uniformity",
    ],
)
def test_operator_default_is_identity_and_immutable(op_id: str) -> None:
    reg = create_default_operator_registry()
    op = reg.get(op_id)
    img = make_gradient_rgb(64, 48)
    orig_copy = img.data.copy()

    out = op.apply(img, op.default_params())

    assert out.shape == img.shape
    assert out.data.dtype == np.float32
    assert np.all(np.isfinite(out.data))
    assert np.array_equal(img.data, orig_copy), f"{op_id} mutated input buffer!"
    assert np.allclose(out.data, img.data, atol=1e-6), f"{op_id} default params not identity!"


def test_exposure_direction() -> None:
    op = create_default_operator_registry().get("exposure")
    img = ImageBuffer(data=np.full((16, 16, 3), 0.25, dtype=np.float32))
    brighter = op.apply(img, {"ev": 1.0})
    darker = op.apply(img, {"ev": -1.0})
    assert np.allclose(brighter.data, 0.5, atol=1e-6)
    assert np.allclose(darker.data, 0.125, atol=1e-6)


def test_white_balance_gains() -> None:
    op = create_default_operator_registry().get("white_balance")
    specs = {s.name: s for s in op.param_specs()}
    assert specs["r_gain"].max_val == 6.0
    assert specs["g_gain"].max_val == 6.0
    assert specs["b_gain"].max_val == 6.0

    img = ImageBuffer(data=np.full((16, 16, 3), 0.1, dtype=np.float32))
    out = op.apply(img, {"r_gain": 6.0, "g_gain": 1.0, "b_gain": 0.5})
    assert np.allclose(out.data[:, :, 0], 0.6, atol=1e-6)
    assert np.allclose(out.data[:, :, 1], 0.1, atol=1e-6)
    assert np.allclose(out.data[:, :, 2], 0.05, atol=1e-6)


def test_hsv_operator_adjustments() -> None:
    op = create_default_operator_registry().get("hsv")
    specs = {s.name: s for s in op.param_specs()}
    for name in ("hue", "saturation", "value"):
        assert specs[name].min_val == 0
        assert specs[name].max_val == 255
        assert specs[name].default == 128

    # Pure mid-red image
    img = ImageBuffer(data=np.tile(np.array([0.6, 0.2, 0.2], dtype=np.float32), (8, 8, 1)))

    # Saturation = 0 -> grayscale (R == G == B)
    desat = op.apply(img, {"hue": 128, "saturation": 0, "value": 128})
    assert np.allclose(desat.data[:, :, 0], desat.data[:, :, 1], atol=1e-5)
    assert np.allclose(desat.data[:, :, 1], desat.data[:, :, 2], atol=1e-5)

    # Value = 0 -> black, Value = 255 -> brighter
    dark = op.apply(img, {"hue": 128, "saturation": 128, "value": 0})
    bright = op.apply(img, {"hue": 128, "saturation": 128, "value": 255})
    assert np.allclose(dark.data, 0.0, atol=1e-6)
    assert float(bright.data.mean()) > float(img.data.mean())

    # Hue shift changes dominant channel
    shifted = op.apply(img, {"hue": 213, "saturation": 128, "value": 128})
    assert not np.allclose(shifted.data, img.data, atol=1e-2)


def test_gamma_direction() -> None:
    op = create_default_operator_registry().get("gamma")
    img = ImageBuffer(data=np.full((16, 16, 3), 0.5, dtype=np.float32))
    brighter = op.apply(img, {"gamma": 2.0})
    darker = op.apply(img, {"gamma": 0.5})
    assert float(brighter.data[0, 0, 0]) > 0.5
    assert float(darker.data[0, 0, 0]) < 0.5


def test_sharpen_boosts_edges() -> None:
    op = create_default_operator_registry().get("sharpen")
    img = make_checkerboard(64, 64, tile=8)
    out = op.apply(img, {"amount": 1.5, "radius": 1.5, "threshold": 0.0})
    assert float(np.std(out.data)) > float(np.std(img.data))


@pytest.mark.parametrize("method", ["gaussian", "bilateral", "nlm"])
def test_denoise_reduces_noise(method: str) -> None:
    rng = np.random.default_rng(42)
    clean = np.full((64, 64, 3), 0.5, dtype=np.float32)
    noisy = np.clip(clean + rng.normal(0.0, 0.08, clean.shape).astype(np.float32), 0.0, 1.0)
    img = ImageBuffer(data=noisy)
    op = create_default_operator_registry().get("denoise")
    out = op.apply(img, {"method": method, "strength": 3.0, "sigma_color": 0.2})
    assert float(np.std(out.data)) < float(np.std(img.data))


def test_ccm_channel_swap_and_row_normalization() -> None:
    op = create_default_operator_registry().get("ccm")
    img = ImageBuffer(data=np.array([[[0.2, 0.5, 0.8]]], dtype=np.float32))
    swap = [[0.0, 1.0, 0.0], [0.0, 0.0, 1.0], [1.0, 0.0, 0.0]]
    out = op.apply(img, {"matrix": swap, "normalize_rows": False, "strength": 1.0})
    assert np.allclose(out.data[0, 0], [0.5, 0.8, 0.2], atol=1e-6)

    # Row normalization keeps neutral gray unchanged
    gray = ImageBuffer(data=np.full((4, 4, 3), 0.5, dtype=np.float32))
    unnorm = [[2.0, 0.0, 0.0], [0.0, 1.5, 0.5], [0.2, 0.2, 0.6]]
    out_norm = op.apply(gray, {"matrix": unnorm, "normalize_rows": True, "strength": 1.0})
    assert np.allclose(out_norm.data, 0.5, atol=1e-6)


def test_distortion_warps_image() -> None:
    op = create_default_operator_registry().get("distortion")
    img = make_checkerboard(64, 64, tile=8)
    out = op.apply(img, {"k1": -0.3, "border_mode": "constant"})
    assert out.shape == img.shape
    assert not np.allclose(out.data, img.data)


def test_uniformity_operator_compensates_vignetting() -> None:
    op = create_default_operator_registry().get("uniformity")
    vig = make_vignetted_image(100, 100, center_val=0.8, falloff=0.35)
    before_corner = float(vig.data[2, 2, 0])
    before_center = float(vig.data[50, 50, 0])

    corrected = op.apply(vig, {"c1": 0.5})
    after_corner = float(corrected.data[2, 2, 0])
    after_center = float(corrected.data[50, 50, 0])

    assert np.isclose(after_center, before_center, atol=1e-3)
    assert after_corner > before_corner
