"""Headless PySide6 GUI & AppController end-to-end smoke test (QT_QPA_PLATFORM=offscreen)."""

from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication
from tests.fixtures.synthetic import make_colorchecker_chart, make_slanted_edge

from iq_ap.core.roi import RectROI
from iq_ap.io.image_saver import save_image
from iq_ap.ui.main_window import MainWindow


def _get_qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    return app  # type: ignore[return-value]


def test_main_window_end_to_end_smoke(tmp_path: Path) -> None:
    app = _get_qapp()
    win = MainWindow(auto_scan_cameras=False)

    # Verify UVC Camera resolution dropdown has the 3 required sizes with 1920x1080 default
    res_items = [win.combo_cam_res.itemData(i) for i in range(win.combo_cam_res.count())]
    assert res_items == [(2592, 1944), (1920, 1080), (1280, 720)]
    assert win.combo_cam_res.currentData() == (1920, 1080)

    # Save a synthetic ColorChecker chart and load it via AppController
    chart_img, _ = make_colorchecker_chart(360, 240)
    img_path = tmp_path / "chart.png"
    save_image(chart_img, img_path)

    win.controller.load_image(img_path)
    win.controller.tasks.wait_for_done(5000)
    app.processEvents()

    assert win.controller.state.source_image is not None
    assert win.pipeline_panel.list_widget.count() == 9

    # Exercise selecting CCM operator (3x3 matrix editor) & toggling Linear RGB
    ccm_row = next(
        i for i, s in enumerate(win.controller.state.pipeline_config.steps) if s.op_id == "ccm"
    )
    win.pipeline_panel.list_widget.setCurrentRow(ccm_row)
    win.controller.set_linear_color_ops(False)
    win.controller.set_linear_color_ops(True)

    # Exercise all ROI overlay modes including per-patch ColorChecker, SNR, and Distortion(%)
    for mode in ("rect", "sfr", "colorchecker", "uniformity", "snr", "distortion", "none"):
        win.controller.set_roi_mode(mode)  # type: ignore[arg-type]
        app.processEvents()

    win.controller.set_roi_mode("colorchecker")
    win._on_cc_patch_edited(1, 100.0, 80.0, 22.0, 20.0)
    assert win.controller.state.colorchecker_roi is not None
    p1 = win.controller.state.colorchecker_roi.patches[0]
    assert p1.overridden is True
    assert p1.cx == 100.0 and p1.width == 22.0

    win.controller.set_roi_mode("snr")
    win._on_snr_patch_edited(19, 80.0, 180.0, 20.0, 18.0)
    assert win.controller.state.snr_roi is not None
    p19 = win.controller.state.snr_roi.patches[0]
    assert p19.overridden is True
    assert p19.cx == 80.0 and p19.width == 20.0

    # Compute all metrics asynchronously and verify UI population
    win.controller.compute_metrics_async()
    win.controller.tasks.wait_for_done(5000)
    app.processEvents()

    assert "psnr" in win.controller.state.metric_results
    assert "ssim" in win.controller.state.metric_results
    assert "laplacian" in win.controller.state.metric_results
    assert "colorchecker" in win.controller.state.metric_results
    assert "uniformity" in win.controller.state.metric_results
    assert "snr" in win.controller.state.metric_results
    assert "distortion" in win.controller.state.metric_results
    assert win.metrics_panel.combo_dist_chart.count() == 3
    assert win.metrics_panel.cc_table.rowCount() == 24
    assert win.metrics_panel.uni_table.rowCount() == 5
    assert win.metrics_panel.snr_table.rowCount() == 6
    assert "%" in win.metrics_panel.lbl_uni_corner_avg.text()
    assert "%" in win.metrics_panel.lbl_uni_min_center.text()

    # Exercise SFR unit switching
    for unit in ("cy/px", "LW/PH", "lp/mm"):
        win.metrics_panel.combo_sfr_unit.setCurrentText(unit)
        app.processEvents()

    # Exercise Multi-SFR (1..10 boxes, checkboxes, and multi-curve table)
    edge_img = make_slanted_edge(240, 240, angle_deg=5.0, blur_sigma=0.9)
    edge_path = tmp_path / "edge.png"
    save_image(edge_img, edge_path)
    win.controller.load_image(edge_path)
    win.controller.tasks.wait_for_done(5000)
    app.processEvents()

    win.controller.set_roi_mode("sfr")
    assert win.metrics_panel.spin_sfr_count.value() == 1
    win.metrics_panel.spin_sfr_count.setValue(3)
    app.processEvents()
    assert win.spin_toolbar_sfr_count.value() == 3
    assert win.controller.state.sfr_roi is not None
    assert win.controller.state.sfr_roi.count == 3
    assert len(win.viewer.roi_manager._sfr_boxes) == 3
    assert all(len(h) == 4 for h in win.viewer.roi_manager._sfr_handles.values())

    win.controller.state.sfr_roi.update_box(1, RectROI(60, 20, 120, 80))
    win.controller.state.sfr_roi.update_box(2, RectROI(60, 130, 120, 80))
    win.controller.compute_metrics_async(["mtf_sfr"])
    win.controller.tasks.wait_for_done(5000)
    app.processEvents()

    assert win.metrics_panel.sfr_table.rowCount() == 3
    assert win.metrics_panel._sfr_curves[1].isVisible() is True
    assert win.metrics_panel._sfr_curves[2].isVisible() is True
    win.metrics_panel.sfr_curve_checkboxes[1].setChecked(False)
    app.processEvents()
    assert win.metrics_panel._sfr_curves[1].isVisible() is False
    win.metrics_panel.sfr_curve_checkboxes[1].setChecked(True)
    app.processEvents()
    assert win.metrics_panel._sfr_curves[1].isVisible() is True

    # Exercise live UVC frame ingestion -> Pipeline -> IQ Metrics -> Capture to .bmp/.jpg/.tiff
    for _ in range(5):
        win.controller.ingest_live_frame(chart_img, fps=30.0)
        win.controller.tasks.wait_for_done(5000)
        app.processEvents()
    assert win.controller.state.processed_image is not None
    assert win.controller.state.preview_proxy is None
    assert len(win.controller.tasks._in_flight) == 0

    cap_path = tmp_path / "uvc_capture.tif"
    win.controller.capture_image_file(cap_path)
    assert cap_path.exists() and cap_path.stat().st_size > 0

    win.close()
    app.processEvents()
