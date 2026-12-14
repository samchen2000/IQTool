"""Integration tests for ProcessingPipeline (Linear RGB + caching), I/O loaders, Presets, and architectural guardrails."""

from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
from tests.fixtures.synthetic import make_gradient_rgb

from iq_ap.core.image_buffer import ImageBuffer
from iq_ap.core.metrics import UniformityMetric
from iq_ap.core.pipeline import PipelineConfig, PipelineStep, ProcessingPipeline
from iq_ap.io.image_saver import save_image
from iq_ap.io.loaders import create_default_loader_registry
from iq_ap.io.preset_io import load_preset, save_preset
from iq_ap.io.report_exporter import export_metrics_csv, export_metrics_json


def test_pipeline_linear_rgb_contiguous_block_and_cache() -> None:
    img = ImageBuffer(data=np.full((32, 32, 3), 0.5, dtype=np.float32), transfer="sRGB")
    pipeline = ProcessingPipeline()

    cfg_linear = PipelineConfig(
        name="LinearTest",
        linear_color_ops=True,
        steps=[
            PipelineStep("exposure", True, {"ev": 1.0}),
            PipelineStep("white_balance", True, {"r_gain": 1.2, "g_gain": 1.0, "b_gain": 0.8}),
            PipelineStep(
                "ccm",
                True,
                {
                    "matrix": [[1, 0, 0], [0, 1, 0], [0, 0, 1]],
                    "normalize_rows": False,
                    "strength": 1.0,
                },
            ),
            PipelineStep("gamma", True, {"gamma": 1.2}),
        ],
    )

    out_linear = pipeline.run(img, cfg_linear, image_token="img1", use_cache=True)
    assert out_linear.transfer == "sRGB"
    # Exposure + WB + CCM are contiguous linear ops -> 1 entry conversion + 1 exit before Gamma = 2 total
    assert pipeline.last_transfer_conversions == 2

    # Modifying only step 4 (Gamma) should hit cache for first 3 steps
    cfg_linear_mod = cfg_linear.clone()
    cfg_linear_mod.steps[3].params["gamma"] = 1.5
    out_cached = pipeline.run(img, cfg_linear_mod, image_token="img1", use_cache=True)
    assert pipeline.last_cache_hits == 3

    # Cached result must exactly match uncached result
    out_uncached = pipeline.run(img, cfg_linear_mod, image_token="img1", use_cache=False)
    assert np.allclose(out_cached.data, out_uncached.data, atol=1e-6)

    # Switching linear_color_ops to False must produce different result for EV +1 on 0.5 sRGB
    cfg_srgb = cfg_linear.clone()
    cfg_srgb.linear_color_ops = False
    out_srgb = pipeline.run(img, cfg_srgb, image_token="img1", use_cache=True)
    assert pipeline.last_transfer_conversions == 0
    assert not np.allclose(out_linear.data, out_srgb.data, atol=1e-3)


def test_loader_registry_and_unicode_save_roundtrip(tmp_path: Path) -> None:
    img = make_gradient_rgb(40, 30)
    loaders = create_default_loader_registry()

    # 8-bit PNG with Traditional Chinese filename (Windows Unicode-path safety)
    p8 = tmp_path / "測試影像_8bit.png"
    save_image(img, p8, bit_depth=8)
    loaded8 = loaders.load(p8)
    assert loaded8.shape == img.shape
    assert loaded8.bit_depth == 8
    assert np.max(np.abs(loaded8.data - img.data)) < (1.5 / 255.0)

    # 16-bit PNG
    p16 = tmp_path / "測試影像_16bit.png"
    save_image(img, p16, bit_depth=16)
    loaded16 = loaders.load(p16)
    assert loaded16.bit_depth == 16
    assert np.max(np.abs(loaded16.data - img.data)) < (2.0 / 65535.0)

    # All 6 capture formats: bmp, jpg, jpeg, png, tif, tiff
    for ext in (".bmp", ".jpg", ".jpeg", ".png", ".tif", ".tiff"):
        out_p = tmp_path / f"capture{ext}"
        saved = save_image(img, out_p, bit_depth=8)
        assert saved.exists() and saved.stat().st_size > 0


def test_uvc_camera_service_resolutions_and_read() -> None:
    from iq_ap.io.camera_service import (
        DEFAULT_UVC_RESOLUTION,
        UVC_RESOLUTIONS,
        CameraService,
    )

    assert DEFAULT_UVC_RESOLUTION == (1920, 1080)
    res_sizes = [res for _, res in UVC_RESOLUTIONS]
    assert res_sizes == [(2592, 1944), (1920, 1080), (1280, 720)]

    class _FakeCap:
        def __init__(self, _idx: int) -> None:
            self._open = True
            self._props: dict[int, float] = {}

        def isOpened(self) -> bool:
            return self._open

        def set(self, prop_id: int, value: float) -> bool:
            self._props[prop_id] = value
            return True

        def get(self, prop_id: int) -> float:
            return self._props.get(prop_id, 0.0)

        def read(self) -> tuple[bool, np.ndarray]:
            frame = np.zeros((32, 48, 3), dtype=np.uint8)
            frame[:, :, 2] = 255  # BGR red -> RGB (1.0, 0.0, 0.0)
            return True, frame

        def release(self) -> None:
            self._open = False

    svc = CameraService(capture_factory=_FakeCap)
    w, h = svc.open(0, DEFAULT_UVC_RESOLUTION)
    assert (w, h) == (1920, 1080)
    buf = svc.read_image_buffer()
    assert buf is not None
    assert buf.shape == (32, 48, 3)
    assert buf.transfer == "sRGB"
    assert np.allclose(buf.data[0, 0], [1.0, 0.0, 0.0], atol=1e-6)
    svc.close()
    assert not svc.is_opened


def test_preset_json_and_yaml_roundtrip(tmp_path: Path) -> None:
    cfg = PipelineConfig.default()
    cfg.name = "測試 Preset"
    cfg.linear_color_ops = False
    cfg.steps[0].params["ev"] = 0.75

    p_json = tmp_path / "preset.json"
    save_preset(cfg, p_json)
    rec_json = load_preset(p_json)
    assert rec_json.name == cfg.name
    assert rec_json.linear_color_ops is False
    assert rec_json.steps[0].params["ev"] == 0.75

    p_yaml = tmp_path / "preset.yaml"
    save_preset(cfg, p_yaml)
    rec_yaml = load_preset(p_yaml)
    assert rec_yaml.linear_color_ops is False
    assert len(rec_yaml.steps) == len(cfg.steps)


def test_report_exporter_json_and_csv(tmp_path: Path) -> None:
    img = make_gradient_rgb(64, 64)
    res = {"uniformity": UniformityMetric().compute(img)}

    j_path = export_metrics_json(res, tmp_path / "report.json")
    c_path = export_metrics_csv(res, tmp_path / "report.csv")
    assert j_path.exists() and "corner_to_center_avg_pct" in j_path.read_text(encoding="utf-8")
    assert c_path.exists() and "min_to_center_pct" in c_path.read_text(encoding="utf-8")


def test_core_io_native_never_import_pyside6() -> None:
    """Enforce AGENTS.md architectural guardrail: core/, io/, native/ must not import PySide6."""
    src_root = Path(__file__).resolve().parents[2] / "src" / "iq_ap"
    for subdir in ("core", "io", "native"):
        for py_file in (src_root / subdir).rglob("*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        assert not alias.name.startswith("PySide6"), (
                            f"Forbidden PySide6 import in {py_file}"
                        )
                elif isinstance(node, ast.ImportFrom) and node.module:
                    assert not node.module.startswith("PySide6"), (
                        f"Forbidden PySide6 import in {py_file}"
                    )
