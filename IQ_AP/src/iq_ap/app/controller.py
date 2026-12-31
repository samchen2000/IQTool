"""Application Controller bridging PySide6 UI signals with the UI-independent Core Engine."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Signal

from iq_ap.app.camera_worker import CameraWorker
from iq_ap.app.state import AppState, ROIMode, build_preview_proxy
from iq_ap.app.worker import AsyncTaskManager
from iq_ap.core.image_buffer import ImageBuffer
from iq_ap.core.metrics import (
    ColorCheckerMetric,
    DistortionMetric,
    LaplacianSharpnessMetric,
    MTFSFRMetric,
    PSNRMetric,
    SNRMetric,
    SSIMMetric,
    UniformityMetric,
    compute_histogram,
)
from iq_ap.core.metrics.base import MetricResult
from iq_ap.core.pipeline import PipelineConfig, ProcessingPipeline
from iq_ap.core.registry import (
    OperatorRegistry,
    create_default_metric_registry,
    create_default_operator_registry,
)
from iq_ap.core.roi import (
    SNRROI,
    ColorCheckerROI,
    DistortionChartType,
    DistortionROI,
    MultiSFRROI,
    RectROI,
    UniformityROI,
)
from iq_ap.io.camera_service import DEFAULT_UVC_RESOLUTION, CameraService
from iq_ap.io.image_saver import save_image
from iq_ap.io.loaders import LoaderRegistry, create_default_loader_registry
from iq_ap.io.preset_io import load_preset, save_preset
from iq_ap.io.report_exporter import export_metrics_csv, export_metrics_json


class AppController(QObject):
    """Coordinates image I/O, async pipeline execution, metrics calculation, and state updates."""

    image_loaded = Signal(object)  # source ImageBuffer
    preview_ready = Signal(object, object)  # (source ImageBuffer, processed ImageBuffer)
    histogram_ready = Signal(object)  # histogram dict
    metrics_ready = Signal(object)  # dict[str, MetricResult]
    pipeline_changed = Signal(object)  # PipelineConfig
    roi_changed = Signal(str)  # active ROIMode
    folder_loaded = Signal(list)  # list[Path]
    camera_state_changed = Signal(bool, str)  # (is_running, info_text)
    status_message = Signal(str)
    error_occurred = Signal(str)

    def __init__(
        self,
        operator_registry: OperatorRegistry | None = None,
        loader_registry: LoaderRegistry | None = None,
        camera_service: CameraService | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self.operator_registry = operator_registry or create_default_operator_registry()
        self.metric_registry = create_default_metric_registry()
        self.loader_registry = loader_registry or create_default_loader_registry()
        self.camera_service = camera_service or CameraService()
        self.pipeline = ProcessingPipeline(self.operator_registry)
        self.state = AppState(pipeline_config=PipelineConfig.default(self.operator_registry))
        self.tasks = AsyncTaskManager(self)
        self._image_counter = 0
        self._camera_worker: CameraWorker | None = None
        self._camera_first_frame = True

    @property
    def is_camera_running(self) -> bool:
        return self._camera_worker is not None and self._camera_worker.isRunning()

    def start_camera(
        self,
        camera_index: int,
        resolution: tuple[int, int] = DEFAULT_UVC_RESOLUTION,
    ) -> None:
        """Start streaming frames from a UVC camera into the live Pipeline & Viewer."""
        self.stop_camera()
        self.pipeline.clear_cache()
        self._camera_first_frame = True
        worker = CameraWorker(
            camera_service=self.camera_service,
            camera_index=int(camera_index),
            resolution=resolution,
            parent=self,
        )
        worker.opened.connect(
            lambda w, h: self._on_camera_opened(int(camera_index), w, h)
        )
        worker.frame_ready.connect(self.ingest_live_frame)
        worker.error_occurred.connect(self._on_camera_error)
        self._camera_worker = worker
        self.status_message.emit(
            f"正在開啟 UVC Camera #{camera_index} ({resolution[0]}x{resolution[1]})..."
        )
        worker.start()

    def stop_camera(self) -> None:
        """Stop live UVC camera streaming cleanly."""
        worker = self._camera_worker
        self._camera_worker = None
        if worker is not None:
            worker.stop()
            worker.wait(1500)
            self.pipeline.clear_cache()
            self.camera_state_changed.emit(False, "未開啟")
            self.status_message.emit("已關閉 UVC Camera")

    def _on_camera_opened(self, camera_index: int, width: int, height: int) -> None:
        info = f"UVC #{camera_index} ({width}x{height})"
        self.camera_state_changed.emit(True, info)
        self.status_message.emit(f"已連接 UVC Camera #{camera_index}：{width}x{height}")

    def _on_camera_error(self, msg: str) -> None:
        self.stop_camera()
        self.error_occurred.emit(msg)

    def ingest_live_frame(self, frame: ImageBuffer, fps: float = 0.0) -> None:
        """Accept a live UVC camera frame, run the current Pipeline, and update UI."""
        prev = self.state.source_image
        size_changed = prev is None or prev.shape != frame.shape

        self._image_counter += 1
        self.state.source_image = frame
        self.state.source_path = None
        self.state.preview_proxy = None

        if self._camera_first_frame or size_changed:
            self._camera_first_frame = False
            self.state.reset_rois_for_image(frame)
            self.image_loaded.emit(frame)
            self.roi_changed.emit(self.state.roi_mode)

        cfg_snapshot = self.state.pipeline_config.clone()

        def _work() -> tuple[ImageBuffer, dict[str, Any]]:
            out = self.pipeline.run(frame, cfg_snapshot, use_cache=False)
            hist = compute_histogram(out, bins=256)
            return out, hist

        def _done(payload: tuple[ImageBuffer, dict[str, Any]]) -> None:
            out_img, hist = payload
            self.state.processed_image = out_img
            self.preview_ready.emit(frame, out_img)
            self.histogram_ready.emit(hist)
            if fps > 0.0:
                self.status_message.emit(
                    f"UVC Camera 即時預覽：{frame.width}x{frame.height} | {fps:.1f} FPS"
                )
            if self._camera_worker is not None:
                self._camera_worker.set_pipeline_busy(False)

        def _err(msg: str) -> None:
            if self._camera_worker is not None:
                self._camera_worker.set_pipeline_busy(False)
            self.error_occurred.emit(f"即時管線運算錯誤：{msg}")

        self.tasks.submit("pipeline", _work, _done, _err, serialize=True)

    def capture_image_file(self, path: str | Path) -> None:
        """Capture and save the current (pipeline-adjusted) image to bmp/jpg/jpeg/png/tif/tiff."""
        img = (
            self.state.processed_image
            if self.state.processed_image is not None
            else self.state.source_image
        )
        if img is None:
            self.error_occurred.emit("尚無可擷取的影像，請先開啟 UVC Camera 或載入影像。")
            return
        try:
            saved = save_image(img, path)
            self.status_message.emit(f"已擷取並儲存影像：{saved.name}")
        except Exception as exc:  # noqa: BLE001
            self.error_occurred.emit(f"擷取圖片失敗：{exc}")

    def load_image(self, path: str | Path) -> None:
        if self.is_camera_running:
            self.stop_camera()
        try:
            img = self.loader_registry.load(path)
        except Exception as exc:  # noqa: BLE001
            self.error_occurred.emit(f"載入影像失敗：{exc}")
            return

        self._image_counter += 1
        self.state.source_image = img
        self.state.source_path = Path(path)
        self.state.preview_proxy = build_preview_proxy(img, max_edge=1600)
        self.state.processed_image = img.clone()
        self.state.metric_results.clear()
        self.state.reset_rois_for_image(img)
        self.pipeline.clear_cache()

        self.image_loaded.emit(img)
        self.roi_changed.emit(self.state.roi_mode)
        self.status_message.emit(
            f"已載入：{self.state.source_path.name} ({img.width}x{img.height}, {img.bit_depth}-bit)"
        )
        self.schedule_pipeline(use_proxy=False)

    def load_folder(self, folder: str | Path) -> None:
        base = Path(folder)
        if not base.is_dir():
            self.error_occurred.emit(f"無效的資料夾：{base}")
            return
        exts = set(self.loader_registry.supported_extensions())
        files = sorted(p for p in base.iterdir() if p.is_file() and p.suffix.lower() in exts)
        self.state.folder_images = files
        self.folder_loaded.emit(files)
        self.status_message.emit(f"資料夾載入完成：找到 {len(files)} 張影像")
        if files:
            self.load_image(files[0])

    def set_reference_image(self, path: str | Path | None) -> None:
        if path is None:
            self.state.reference_image = None
            self.state.reference_path = None
            self.status_message.emit("已清除 Reference 基準圖（將改以原圖比較）")
            return
        try:
            ref = self.loader_registry.load(path)
        except Exception as exc:  # noqa: BLE001
            self.error_occurred.emit(f"載入 Reference 失敗：{exc}")
            return
        self.state.reference_image = ref
        self.state.reference_path = Path(path)
        self.status_message.emit(f"已設定 Reference：{self.state.reference_path.name}")

    def set_linear_color_ops(self, enabled: bool) -> None:
        if self.state.pipeline_config.linear_color_ops == enabled:
            return
        self.state.push_undo()
        self.state.pipeline_config.linear_color_ops = bool(enabled)
        self.pipeline_changed.emit(self.state.pipeline_config)
        self.schedule_pipeline(use_proxy=False)

    def set_step_enabled(self, index: int, enabled: bool) -> None:
        if not (0 <= index < len(self.state.pipeline_config.steps)):
            return
        self.state.push_undo()
        self.state.pipeline_config.steps[index].enabled = bool(enabled)
        self.pipeline_changed.emit(self.state.pipeline_config)
        self.schedule_pipeline(use_proxy=False)

    def update_step_params(
        self,
        index: int,
        params: dict[str, Any],
        *,
        interactive: bool = False,
        record_undo: bool = False,
    ) -> None:
        if not (0 <= index < len(self.state.pipeline_config.steps)):
            return
        if record_undo:
            self.state.push_undo()
        step = self.state.pipeline_config.steps[index]
        op = self.operator_registry.get(step.op_id)
        step.params = op.sanitize_params(params)
        self.schedule_pipeline(use_proxy=interactive)

    def move_step(self, index: int, delta: int) -> int:
        steps = self.state.pipeline_config.steps
        new_idx = index + delta
        if not (0 <= index < len(steps) and 0 <= new_idx < len(steps)):
            return index
        self.state.push_undo()
        steps[index], steps[new_idx] = steps[new_idx], steps[index]
        self.pipeline_changed.emit(self.state.pipeline_config)
        self.schedule_pipeline(use_proxy=False)
        return new_idx

    def reset_step(self, index: int) -> None:
        if not (0 <= index < len(self.state.pipeline_config.steps)):
            return
        self.state.push_undo()
        step = self.state.pipeline_config.steps[index]
        op = self.operator_registry.get(step.op_id)
        step.params = op.default_params()
        self.pipeline_changed.emit(self.state.pipeline_config)
        self.schedule_pipeline(use_proxy=False)

    def reset_all_steps(self) -> None:
        self.state.push_undo()
        linear = self.state.pipeline_config.linear_color_ops
        self.state.pipeline_config = PipelineConfig.default(self.operator_registry)
        self.state.pipeline_config.linear_color_ops = linear
        self.pipeline_changed.emit(self.state.pipeline_config)
        self.schedule_pipeline(use_proxy=False)

    def undo(self) -> None:
        if self.state.undo():
            self.pipeline_changed.emit(self.state.pipeline_config)
            self.schedule_pipeline(use_proxy=False)
            self.status_message.emit("已復原 (Undo)")

    def redo(self) -> None:
        if self.state.redo():
            self.pipeline_changed.emit(self.state.pipeline_config)
            self.schedule_pipeline(use_proxy=False)
            self.status_message.emit("已重做 (Redo)")

    def set_roi_mode(self, mode: ROIMode) -> None:
        self.state.roi_mode = mode
        self.roi_changed.emit(mode)

    def update_rect_roi(self, roi: RectROI) -> None:
        self.state.rect_roi = roi

    def update_sfr_roi(self, roi: MultiSFRROI) -> None:
        self.state.sfr_roi = roi

    def set_sfr_roi_count(self, count: int) -> None:
        """Set the number of MTF (SFR) slanted-edge ROI boxes (1..10)."""
        n = max(1, min(10, int(count)))
        self.state.sfr_roi_count = n
        img = self.state.source_image
        if img is not None:
            if self.state.sfr_roi is None:
                self.state.sfr_roi = MultiSFRROI.from_image_bounds(img.width, img.height, count=n)
            else:
                self.state.sfr_roi.set_count(n, img.width, img.height)
        if self.state.roi_mode == "sfr":
            self.roi_changed.emit("sfr")

    def update_colorchecker_roi(self, cc_roi: ColorCheckerROI) -> None:
        self.state.colorchecker_roi = cc_roi

    def update_uniformity_roi(
        self, u_roi: UniformityROI, *, refresh_overlay: bool = True
    ) -> None:
        self.state.uniformity_roi = u_roi
        if refresh_overlay:
            self.roi_changed.emit(self.state.roi_mode)

    def update_snr_roi(self, snr_roi: SNRROI) -> None:
        self.state.snr_roi = snr_roi

    def update_distortion_roi(self, distortion_roi: DistortionROI) -> None:
        self.state.distortion_roi = distortion_roi

    def set_distortion_chart_type(self, chart_type: DistortionChartType) -> None:
        self.state.distortion_chart_type = chart_type
        if self.state.distortion_roi is not None:
            self.state.distortion_roi.chart_type = chart_type

    def schedule_pipeline(self, *, use_proxy: bool = False) -> None:
        if self.state.source_image is None:
            return

        src_full = self.state.source_image
        src_run = (
            self.state.preview_proxy
            if (use_proxy and self.state.preview_proxy is not None)
            else src_full
        )
        cfg_snapshot = self.state.pipeline_config.clone()
        token = f"img_{self._image_counter}_{'proxy' if use_proxy else 'full'}"
        cache_enabled = not self.is_camera_running

        def _work() -> tuple[ImageBuffer, dict[str, Any]]:
            out = self.pipeline.run(
                src_run, cfg_snapshot, image_token=token, use_cache=cache_enabled
            )
            hist = compute_histogram(out, bins=256)
            return out, hist

        def _done(payload: tuple[ImageBuffer, dict[str, Any]]) -> None:
            out_img, hist = payload
            if not use_proxy:
                self.state.processed_image = out_img
            display_src = src_run
            self.preview_ready.emit(display_src, out_img)
            self.histogram_ready.emit(hist)

        self.tasks.submit(
            "pipeline",
            _work,
            _done,
            lambda msg: self.error_occurred.emit(f"Pipeline 運算錯誤：{msg}"),
            serialize=True,
        )

    def compute_metrics_async(self, metric_ids: list[str] | None = None) -> None:
        if self.state.source_image is None:
            self.error_occurred.emit("請先載入一張影像再進行量化分析。")
            return

        src_full = self.state.source_image
        cfg_snapshot = self.state.pipeline_config.clone()
        ref_img = self.state.reference_image if self.state.reference_image is not None else src_full
        rect_roi = self.state.rect_roi if self.state.roi_mode == "rect" else None
        sfr_roi = self.state.sfr_roi
        cc_roi = self.state.colorchecker_roi
        u_roi = self.state.uniformity_roi
        snr_roi = self.state.snr_roi
        distortion_roi = self.state.distortion_roi
        distortion_chart_type = self.state.distortion_chart_type
        token = f"img_{self._image_counter}_full"
        selected = set(
            metric_ids
            or [
                "psnr",
                "ssim",
                "laplacian",
                "colorchecker",
                "mtf_sfr",
                "uniformity",
                "snr",
                "distortion",
            ]
        )

        self.status_message.emit("正在於原始解析度計算 IQ 量化指標...")

        def _work() -> tuple[ImageBuffer, dict[str, MetricResult]]:
            full_out = self.pipeline.run(src_full, cfg_snapshot, image_token=token, use_cache=True)
            results: dict[str, MetricResult] = {}

            if "psnr" in selected and full_out.shape == ref_img.shape:
                results["psnr"] = PSNRMetric().compute(full_out, reference=ref_img, roi=rect_roi)
            if "ssim" in selected and full_out.shape == ref_img.shape:
                results["ssim"] = SSIMMetric().compute(full_out, reference=ref_img, roi=rect_roi)
            if "laplacian" in selected:
                results["laplacian"] = LaplacianSharpnessMetric().compute(full_out, roi=rect_roi)
            if "colorchecker" in selected:
                results["colorchecker"] = ColorCheckerMetric().compute(full_out, roi=cc_roi)
            if "mtf_sfr" in selected:
                try:
                    results["mtf_sfr"] = MTFSFRMetric().compute(full_out, roi=sfr_roi)
                except ValueError as exc:
                    results["mtf_sfr"] = MetricResult(
                        metric_id="mtf_sfr",
                        display_name="MTF (SFR) 斜邊解析力",
                        metadata={"error": str(exc)},
                    )
            if "uniformity" in selected:
                results["uniformity"] = UniformityMetric().compute(full_out, roi=u_roi)
            if "snr" in selected:
                results["snr"] = SNRMetric().compute(full_out, roi=snr_roi)
            if "distortion" in selected:
                try:
                    results["distortion"] = DistortionMetric().compute(
                        full_out,
                        roi=distortion_roi,
                        options={"chart_type": distortion_chart_type},
                    )
                except ValueError as exc:
                    results["distortion"] = MetricResult(
                        metric_id="distortion",
                        display_name="Distortion (%) 鏡頭畸變分析",
                        metadata={"error": str(exc), "chart_type": distortion_chart_type},
                    )

            return full_out, results

        def _done(payload: tuple[ImageBuffer, dict[str, MetricResult]]) -> None:
            full_out, results = payload
            self.state.processed_image = full_out
            self.state.metric_results.update(results)
            self.metrics_ready.emit(dict(self.state.metric_results))
            self.status_message.emit("IQ 量化指標計算完成。")

        self.tasks.submit(
            "metrics",
            _work,
            _done,
            lambda msg: self.error_occurred.emit(f"量化計算失敗：{msg}"),
        )

    def save_preset_file(self, path: str | Path) -> None:
        try:
            saved = save_preset(self.state.pipeline_config, path)
            self.status_message.emit(f"已儲存 Preset：{saved.name}")
        except Exception as exc:  # noqa: BLE001
            self.error_occurred.emit(f"儲存 Preset 失敗：{exc}")

    def load_preset_file(self, path: str | Path) -> None:
        try:
            loaded = load_preset(path)
        except Exception as exc:  # noqa: BLE001
            self.error_occurred.emit(f"載入 Preset 失敗：{exc}")
            return
        self.state.push_undo()
        self.state.pipeline_config = loaded
        self.pipeline_changed.emit(self.state.pipeline_config)
        self.schedule_pipeline(use_proxy=False)
        self.status_message.emit(f"已載入 Preset：{Path(path).name}")

    def export_processed_image(self, path: str | Path) -> None:
        if self.state.source_image is None:
            self.error_occurred.emit("尚無可匯出的影像。")
            return
        try:
            full_out = self.pipeline.run(
                self.state.source_image,
                self.state.pipeline_config,
                image_token=f"img_{self._image_counter}_full",
                use_cache=True,
            )
            saved = save_image(full_out, path)
            self.status_message.emit(f"已匯出影像：{saved.name}")
        except Exception as exc:  # noqa: BLE001
            self.error_occurred.emit(f"匯出影像失敗：{exc}")

    def export_metrics_report(self, path: str | Path) -> None:
        if not self.state.metric_results:
            self.error_occurred.emit("尚無可匯出的量化結果，請先執行計算。")
            return
        target = Path(path)
        try:
            if target.suffix.lower() == ".csv":
                export_metrics_csv(self.state.metric_results, target)
            else:
                export_metrics_json(self.state.metric_results, target)
            self.status_message.emit(f"已匯出量化報告：{target.name}")
        except Exception as exc:  # noqa: BLE001
            self.error_occurred.emit(f"匯出報告失敗：{exc}")
