"""Unit tests for all 6 MVP IQ metrics, ROI models, and histogram."""

from __future__ import annotations

import math

import cv2
import numpy as np
from tests.fixtures.synthetic import (
    make_checkerboard,
    make_colorchecker_chart,
    make_gradient_rgb,
    make_slanted_edge,
    make_vignetted_image,
)

from iq_ap.core.image_buffer import ImageBuffer
from iq_ap.core.metrics import (
    ColorCheckerMetric,
    LaplacianSharpnessMetric,
    MTFSFRMetric,
    PSNRMetric,
    SNRMetric,
    SSIMMetric,
    UniformityMetric,
    compute_histogram,
    convert_sfr_frequency,
)
from iq_ap.core.roi import SNRROI, MultiSFRROI, RectROI, UniformityROI


def test_psnr_and_ssim_identical_and_degraded() -> None:
    img = make_gradient_rgb(64, 64)
    psnr_m = PSNRMetric()
    ssim_m = SSIMMetric()

    res_p_same = psnr_m.compute(img, reference=img)
    res_s_same = ssim_m.compute(img, reference=img)
    assert math.isinf(res_p_same.summary["psnr_db"])
    assert np.isclose(res_s_same.summary["ssim"], 1.0, atol=1e-6)

    noisy = img.clone(data=np.clip(img.data + 0.05, 0.0, 1.0))
    res_p_diff = psnr_m.compute(noisy, reference=img)
    res_s_diff = ssim_m.compute(noisy, reference=img)
    assert 20.0 < res_p_diff.summary["psnr_db"] < 35.0
    assert 0.5 < res_s_diff.summary["ssim"] < 1.0

    # RectROI support
    roi = RectROI(10, 10, 32, 32)
    res_p_roi = psnr_m.compute(noisy, reference=img, roi=roi)
    assert math.isfinite(res_p_roi.summary["psnr_db"])


def test_laplacian_sharp_exceeds_blurred() -> None:
    sharp = make_checkerboard(96, 96, tile=8)
    blurred_arr = cv2.GaussianBlur(sharp.data, (0, 0), sigmaX=2.5)
    blurred = sharp.clone(data=blurred_arr)

    m = LaplacianSharpnessMetric()
    s_sharp = m.compute(sharp).summary["laplacian_var"]
    s_blur = m.compute(blurred).summary["laplacian_var"]
    assert s_sharp > s_blur * 3.0


def test_colorchecker_ideal_chart_and_per_patch_override() -> None:
    chart, cc_roi = make_colorchecker_chart()
    metric = ColorCheckerMetric()

    res = metric.compute(chart, roi=cc_roi)
    assert res.summary["mean_delta_e_00"] < 0.05
    assert res.summary["max_delta_e_00"] < 0.1
    assert res.summary["mean_delta_c_ab"] < 0.05
    assert res.summary["max_delta_c_ab"] < 0.1
    assert "delta_c_ab" in res.tables["patches"][0]
    assert "delta_e_76" not in res.tables["patches"][0]
    assert len(res.tables["patches"]) == 24

    # Individually move patch #1 (Dark Skin) onto patch #19 (White 9.5) and resize it
    patch19 = cc_roi.patches[18]
    cc_roi.set_patch(1, cx=patch19.cx, cy=patch19.cy, width=10.0, height=10.0)
    assert cc_roi.patches[0].overridden is True

    # Recomputing corners with respect_overrides=True must keep patch #1 overridden
    cc_roi.recompute_patches(respect_overrides=True)
    assert cc_roi.patches[0].overridden is True
    assert np.isclose(cc_roi.patches[0].cx, patch19.cx)
    assert np.isclose(cc_roi.patches[0].width, 10.0)

    res_overridden = metric.compute(chart, roi=cc_roi)
    # Patch #1 now samples White instead of Dark Skin -> huge Delta E on patch #1 only
    p1_de = res_overridden.tables["patches"][0]["delta_e_00"]
    p2_de = res_overridden.tables["patches"][1]["delta_e_00"]
    assert p1_de > 30.0
    assert p2_de < 0.1

    # Resetting overrides restores ideal score
    cc_roi.reset_patch_overrides()
    assert cc_roi.patches[0].overridden is False
    res_reset = metric.compute(chart, roi=cc_roi)
    assert res_reset.summary["mean_delta_e_00"] < 0.05


def test_mtf_sfr_sharp_vs_blur_thresholds_and_unit_conversion() -> None:
    sharp_edge = make_slanted_edge(200, 200, angle_deg=5.0, blur_sigma=0.7)
    blur_edge = make_slanted_edge(200, 200, angle_deg=5.0, blur_sigma=2.2)

    roi = RectROI(50, 50, 100, 100)
    metric = MTFSFRMetric()

    res_sharp = metric.compute(sharp_edge, roi=roi)
    res_blur = metric.compute(blur_edge, roi=roi)

    s50 = res_sharp.summary["mtf50_cy_px"]
    s30 = res_sharp.summary["mtf30_cy_px"]
    s20 = res_sharp.summary["mtf20_cy_px"]
    b50 = res_blur.summary["mtf50_cy_px"]

    assert 0.05 < b50 < s50 <= 0.5
    assert s50 <= s30 <= s20 <= 0.5
    assert "sfr" in res_sharp.curves
    freqs, mtf_vals = res_sharp.curves["sfr"]
    assert len(freqs) > 10 and len(freqs) == len(mtf_vals)
    assert np.isclose(mtf_vals[0], 1.0, atol=1e-3)

    # Unit conversions
    assert np.isclose(convert_sfr_frequency(0.25, "cy/px"), 0.25)
    assert np.isclose(convert_sfr_frequency(0.25, "LW/PH", image_height=1000), 500.0)
    assert np.isclose(convert_sfr_frequency(0.25, "lp/mm", pixel_pitch_um=2.0), 125.0)


def test_multi_sfr_roi_and_metric_compute() -> None:
    edge_img = make_slanted_edge(240, 240, angle_deg=5.0, blur_sigma=0.9)

    multi = MultiSFRROI.from_image_bounds(240, 240, count=1)
    assert multi.count == 1
    assert multi.boxes[0].roi_id == 1

    # Resize up to 3, customize box #1 and #2 onto the edge, leave #3 in flat left region
    multi.set_count(3, 240, 240)
    assert [b.roi_id for b in multi.boxes] == [1, 2, 3]
    multi.update_box(1, RectROI(60, 20, 120, 80))
    multi.update_box(2, RectROI(60, 130, 120, 80))
    multi.update_box(3, RectROI(2, 2, 30, 30))

    # Expanding to 5 preserves customized boxes #1..#3, shrinking back to 3 keeps them
    multi.set_count(5, 240, 240)
    assert multi.count == 5
    assert multi.boxes[0].rect.y == 20.0
    multi.set_count(3, 240, 240)
    assert multi.count == 3

    res = MTFSFRMetric().compute(edge_img, roi=multi)
    assert res.summary["roi_count"] == 3.0
    assert "sfr_1" in res.curves and "sfr_2" in res.curves and "sfr" in res.curves
    assert "sfr_3" not in res.curves
    rows = res.tables["rois"]
    assert len(rows) == 3
    assert rows[0]["roi_id"] == 1 and rows[0]["error"] == "" and rows[0]["mtf50_cy_px"] > 0.05
    assert rows[1]["roi_id"] == 2 and rows[1]["error"] == "" and rows[1]["mtf50_cy_px"] > 0.05
    assert rows[2]["roi_id"] == 3 and rows[2]["error"] != ""


def test_uniformity_5_zones_corner_and_min_to_center() -> None:
    metric = UniformityMetric()

    # 1. Flat field -> Corner/Center == 100%, Min/Center == 100%
    flat = ImageBuffer(data=np.full((100, 100, 3), 0.6, dtype=np.float32))
    res_flat = metric.compute(flat, roi=UniformityROI(box_ratio=0.1, margin_ratio=0.05))
    assert np.isclose(res_flat.summary["corner_to_center_avg_pct"], 100.0, atol=1e-4)
    assert np.isclose(res_flat.summary["min_to_center_pct"], 100.0, atol=1e-4)
    assert len(res_flat.tables["zones"]) == 5

    # 2. Vignetted field -> Corner/Center < 100% and Min/Center <= Corner/Center avg
    vig = make_vignetted_image(200, 200, center_val=0.8, falloff=0.5)
    res_vig = metric.compute(vig, roi=UniformityROI(box_ratio=0.1, margin_ratio=0.05))
    corner_avg = res_vig.summary["corner_to_center_avg_pct"]
    min_ratio = res_vig.summary["min_to_center_pct"]
    assert 40.0 < corner_avg < 85.0
    assert min_ratio <= corner_avg + 1e-4
    for key in (
        "corner_tl_to_center_pct",
        "corner_tr_to_center_pct",
        "corner_bl_to_center_pct",
        "corner_br_to_center_pct",
    ):
        assert key in res_vig.summary


def test_histogram_stats() -> None:
    img = make_gradient_rgb(64, 64)
    h = compute_histogram(img, bins=256)
    assert h["R"].shape == (256,)
    assert h["Y"].shape == (256,)
    assert 0.3 < float(h["mean_luma"]) < 0.7


def test_snr_metric_gray_patches_and_override() -> None:
    chart, cc_roi = make_colorchecker_chart(360, 240)
    rng = np.random.default_rng(123)
    noisy_data = np.clip(chart.data + rng.normal(0.0, 0.015, chart.shape).astype(np.float32), 0.0, 1.0)
    noisy_chart = chart.clone(data=noisy_data)

    # Align SNRROI to Row 4 (#19-#24) of the synthetic ColorChecker
    tl_x, tl_y = cc_roi.corners[0]
    tr_x, tr_y = cc_roi.corners[1]
    br_x, br_y = cc_roi.corners[2]
    bl_x, bl_y = cc_roi.corners[3]
    row4_tl = (tl_x + 0.75 * (bl_x - tl_x), tl_y + 0.75 * (bl_y - tl_y))
    row4_tr = (tr_x + 0.75 * (br_x - tr_x), tr_y + 0.75 * (br_y - tr_y))
    snr_roi = SNRROI(corners=[row4_tl, row4_tr, (br_x, br_y), (bl_x, bl_y)])

    res = SNRMetric().compute(noisy_chart, roi=snr_roi)
    assert len(res.tables["patches"]) == 6
    assert [r["patch_id"] for r in res.tables["patches"]] == [19, 20, 21, 22, 23, 24]
    for ch in ("r_snr", "g_snr", "b_snr", "y_snr"):
        zones, vals = res.curves[ch]
        assert zones == [1, 2, 3, 4, 5, 6]
        assert len(vals) == 6
        # Brighter patch (#19 White, Zone 1) should have higher SNR than darker patch (#24 Black, Zone 6)
        assert vals[0] > vals[5]
    assert res.summary["snr_bw_y_db"] > 10.0

    # Test single patch override (#19)
    snr_roi.set_patch(19, cx=100.0, cy=200.0, width=18.0, height=18.0)
    assert snr_roi.patches[0].overridden is True
    snr_roi.recompute_patches(respect_overrides=True)
    assert snr_roi.patches[0].cx == 100.0 and snr_roi.patches[0].width == 18.0
    snr_roi.reset_patch_overrides()
    assert snr_roi.patches[0].overridden is False

    # Rectangular set_rect keeps axis-aligned corners (no perspective skew)
    snr_roi.set_rect(RectROI(20.0, 120.0, 240.0, 40.0), respect_overrides=False)
    assert snr_roi.corners == [(20.0, 120.0), (260.0, 120.0), (260.0, 160.0), (20.0, 160.0)]
    assert np.isclose(snr_roi.patches[0].cy, 140.0)
    assert np.isclose(snr_roi.patches[5].cy, 140.0)


def _make_dot_grid_chart(width: int = 360, height: int = 270) -> ImageBuffer:
    import cv2

    canvas = np.full((height, width, 3), 240, dtype=np.uint8)
    for gy in range(45, height - 30, 36):
        for gx in range(45, width - 30, 36):
            cv2.circle(canvas, (gx, gy), 7, (20, 20, 20), -1, lineType=cv2.LINE_AA)
    return ImageBuffer(data=(canvas.astype(np.float32) / 255.0))


def _make_line_grid_chart(width: int = 360, height: int = 270) -> ImageBuffer:
    import cv2

    canvas = np.full((height, width, 3), 245, dtype=np.uint8)
    for gy in range(40, height - 20, 38):
        cv2.line(canvas, (20, gy), (width - 20, gy), (20, 20, 20), 2)
    for gx in range(40, width - 20, 38):
        cv2.line(canvas, (gx, 20), (gx, height - 20), (20, 20, 20), 2)
    return ImageBuffer(data=(canvas.astype(np.float32) / 255.0))


def test_distortion_roi_locks_aspect_ratio_on_all_corners() -> None:
    from iq_ap.core.roi import DistortionROI

    d_roi = DistortionROI.from_image_bounds(800, 600, margin=0.1)
    init_ratio = d_roi.aspect_ratio
    assert np.isclose(init_ratio, 4.0 / 3.0, atol=1e-6)

    for corner_idx, (tx, ty) in [
        (0, (120.0, 150.0)),
        (1, (650.0, 120.0)),
        (2, (700.0, 480.0)),
        (3, (140.0, 500.0)),
    ]:
        r = d_roi.resize_from_corner(corner_idx, tx, ty)
        assert np.isclose(r.width / r.height, init_ratio, atol=1e-4)


def test_distortion_metric_supports_three_chart_types_and_detects_barrel() -> None:
    from iq_ap.core.metrics import DistortionMetric
    from iq_ap.core.operators import DistortionOperator
    from iq_ap.core.roi import DistortionROI

    metric = DistortionMetric()

    # 1. Undistorted Checkerboard (~0% distortion)
    cb = make_checkerboard(360, 270, tile=30)
    res_cb = metric.compute(
        cb,
        roi=DistortionROI.from_image_bounds(360, 270, margin=0.05, chart_type="checkerboard"),
    )
    assert abs(res_cb.summary["max_optical_distortion_pct"]) < 1.0
    assert abs(res_cb.summary["min_optical_distortion_pct"]) < 1.0
    assert abs(res_cb.summary["smia_tv_distortion_pct"]) < 1.0
    assert len(res_cb.curves["distortion_fit"][0]) == 101

    # 2. Barrel-distorted Checkerboard (k1 > 0 in OpenCV undistort/remap warps corners inward)
    cb_barrel = DistortionOperator().apply(cb, {"k1": 0.25, "zoom": 1.0, "border_mode": "constant"})
    res_barrel = metric.compute(
        cb_barrel,
        roi=DistortionROI.from_image_bounds(360, 270, margin=0.05, chart_type="checkerboard"),
    )
    assert res_barrel.summary["min_optical_distortion_pct"] < -1.0
    assert res_barrel.summary["smia_tv_distortion_pct"] < -0.5

    # 3. Dot Grid chart
    dots = _make_dot_grid_chart(360, 270)
    res_dots = metric.compute(
        dots,
        roi=DistortionROI.from_image_bounds(360, 270, margin=0.05, chart_type="dot_grid"),
    )
    assert res_dots.summary["detected_points"] >= 16
    assert abs(res_dots.summary["smia_tv_distortion_pct"]) < 1.0

    # 4. Grid / TV Distortion chart
    grid = _make_line_grid_chart(360, 270)
    res_grid = metric.compute(
        grid,
        roi=DistortionROI.from_image_bounds(360, 270, margin=0.05, chart_type="grid"),
    )
    assert res_grid.summary["detected_points"] >= 16
    assert abs(res_grid.summary["smia_tv_distortion_pct"]) < 1.0
