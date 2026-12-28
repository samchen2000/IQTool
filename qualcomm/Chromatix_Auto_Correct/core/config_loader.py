"""Configuration, limits profile loading, and file logging setup."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class HostConfig:
    """Host PC toolchain and directory paths."""

    parameter_parser_bin: Path
    chromatix_project_dir: Path
    output_bin_dir: Path
    backup_dir: Path
    capture_dir: Path
    limits_file: Path
    project_name: str = "Default"


@dataclass(frozen=True)
class TargetConfig:
    """QCS6490 Yocto target device parameters."""

    adb_serial: str
    sensor_bin_name: str
    camera_lib_path: str
    service_name: str
    remount_rw: bool
    journal_monitor_sec: float
    capture_width: int
    capture_height: int
    capture_format: str
    warmup_frames: int
    remote_tmp_dir: str


@dataclass(frozen=True)
class EvaluationConfig:
    """ROI and guardrail thresholds for IQ evaluation."""

    snr_roi_norm: tuple[float, float, float, float]
    mtf_roi_norm: tuple[float, float, float, float]
    max_mtf_drop_ratio: float = 0.15


@dataclass(frozen=True)
class LoggingConfig:
    """File logging configuration (keeps terminal concise per AGENTS.md)."""

    log_file: Path
    level: str = "DEBUG"


@dataclass(frozen=True)
class AppConfig:
    """Top-level application configuration parsed from config.yaml."""

    base_dir: Path
    config_path: Path
    host: HostConfig
    target: TargetConfig
    evaluation: EvaluationConfig
    logging: LoggingConfig


@dataclass(frozen=True)
class ParamLimit:
    """Safety boundary definition for a single ISP parameter."""

    name: str
    xml_tag: str
    param_type: str
    min_val: float
    max_val: float
    step: float
    default: float
    description: str = ""


@dataclass(frozen=True)
class ModuleLimitProfile:
    """Parameter safety definitions for a single Chromatix 7 ISP module."""

    module_id: str
    display_name: str
    xml_glob: str
    trigger_type: str  # "gain" or "lux"
    description: str = ""
    params: dict[str, ParamLimit] = field(default_factory=dict)


@dataclass(frozen=True)
class LimitsConfig:
    """Parsed profiles/limits.yaml containing all module guardrails."""

    schema_version: str
    platform: str
    modules: dict[str, ModuleLimitProfile]


def _resolve_path(base_dir: Path, raw: str) -> Path:
    """Resolve relative paths against the project root directory."""
    p = Path(raw)
    if p.is_absolute():
        return p
    return (base_dir / p).resolve()


def load_config(config_path: str | Path = "config.yaml") -> AppConfig:
    """Load and validate `config.yaml` into a strongly typed `AppConfig`."""
    cfg_file = Path(config_path).resolve()
    if not cfg_file.is_file():
        raise FileNotFoundError(f"找不到設定檔：{cfg_file}")

    base_dir = cfg_file.parent
    raw: dict[str, Any] = yaml.safe_load(cfg_file.read_text(encoding="utf-8")) or {}

    host_raw = raw.get("host", {})
    target_raw = raw.get("target", {})
    eval_raw = raw.get("evaluation", {})
    log_raw = raw.get("logging", {})

    host = HostConfig(
        parameter_parser_bin=_resolve_path(
            base_dir, str(host_raw.get("parameter_parser_bin", "ParameterParser"))
        ),
        chromatix_project_dir=_resolve_path(
            base_dir, str(host_raw.get("chromatix_project_dir", "./chromatix_projects"))
        ),
        output_bin_dir=_resolve_path(base_dir, str(host_raw.get("output_bin_dir", "./build_out"))),
        backup_dir=_resolve_path(base_dir, str(host_raw.get("backup_dir", "./backups"))),
        capture_dir=_resolve_path(base_dir, str(host_raw.get("capture_dir", "./captures"))),
        limits_file=_resolve_path(
            base_dir, str(host_raw.get("limits_file", "./profiles/limits.yaml"))
        ),
        project_name=str(host_raw.get("project_name", "Default")),
    )

    target = TargetConfig(
        adb_serial=str(target_raw.get("adb_serial", "")).strip(),
        sensor_bin_name=str(target_raw.get("sensor_bin_name", "com.qti.tuned.imx577.bin")),
        camera_lib_path=str(target_raw.get("camera_lib_path", "/usr/lib/camera")),
        service_name=str(target_raw.get("service_name", "qmmf-server")),
        remount_rw=bool(target_raw.get("remount_rw", True)),
        journal_monitor_sec=float(target_raw.get("journal_monitor_sec", 3.0)),
        capture_width=int(target_raw.get("capture_width", 1920)),
        capture_height=int(target_raw.get("capture_height", 1080)),
        capture_format=str(target_raw.get("capture_format", "NV12")),
        warmup_frames=int(target_raw.get("warmup_frames", 15)),
        remote_tmp_dir=str(target_raw.get("remote_tmp_dir", "/tmp/iq_cli_capture")),
    )

    snr_roi = tuple(float(v) for v in eval_raw.get("snr_roi_norm", [0.35, 0.35, 0.30, 0.30]))
    mtf_roi = tuple(float(v) for v in eval_raw.get("mtf_roi_norm", [0.20, 0.20, 0.25, 0.25]))
    if len(snr_roi) != 4 or len(mtf_roi) != 4:
        raise ValueError("evaluation.snr_roi_norm 與 mtf_roi_norm 必須為 4 個浮點數 [x, y, w, h]。")

    evaluation = EvaluationConfig(
        snr_roi_norm=(snr_roi[0], snr_roi[1], snr_roi[2], snr_roi[3]),
        mtf_roi_norm=(mtf_roi[0], mtf_roi[1], mtf_roi[2], mtf_roi[3]),
        max_mtf_drop_ratio=float(eval_raw.get("max_mtf_drop_ratio", 0.15)),
    )

    log_cfg = LoggingConfig(
        log_file=_resolve_path(base_dir, str(log_raw.get("log_file", "./logs/iq_cli.log"))),
        level=str(log_raw.get("level", "DEBUG")).upper(),
    )

    return AppConfig(
        base_dir=base_dir,
        config_path=cfg_file,
        host=host,
        target=target,
        evaluation=evaluation,
        logging=log_cfg,
    )


def load_limits(limits_path: str | Path) -> LimitsConfig:
    """Load parameter safety boundaries from `profiles/limits.yaml`."""
    path = Path(limits_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"找不到安全邊界設定檔：{path}")

    raw: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    modules: dict[str, ModuleLimitProfile] = {}

    for mod_id, mod_data in (raw.get("modules") or {}).items():
        params: dict[str, ParamLimit] = {}
        for p_name, p_data in (mod_data.get("params") or {}).items():
            params[p_name] = ParamLimit(
                name=p_name,
                xml_tag=str(p_data.get("xml_tag", p_name)),
                param_type=str(p_data.get("type", "float")),
                min_val=float(p_data["min"]),
                max_val=float(p_data["max"]),
                step=float(p_data.get("step", 0.05)),
                default=float(p_data.get("default", p_data["min"])),
                description=str(p_data.get("description", "")),
            )
        modules[mod_id] = ModuleLimitProfile(
            module_id=mod_id,
            display_name=str(mod_data.get("display_name", mod_id)),
            xml_glob=str(mod_data.get("xml_glob", f"*{mod_id}*.xml")),
            trigger_type=str(mod_data.get("trigger_type", "gain")),
            description=str(mod_data.get("description", "")),
            params=params,
        )

    return LimitsConfig(
        schema_version=str(raw.get("schema_version", "1.0")),
        platform=str(raw.get("platform", "QCS6490")),
        modules=modules,
    )


def setup_logging(log_file: Path, level: str = "DEBUG") -> logging.Logger:
    """Configure file-based detailed logging to `./logs/iq_cli.log`."""
    log_file.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("iq_cli")
    logger.setLevel(getattr(logging, level.upper(), logging.DEBUG))

    # Avoid duplicate handlers on repeated invocations
    resolved_target = str(log_file.resolve())
    for handler in logger.handlers:
        if isinstance(handler, logging.FileHandler) and handler.baseFilename == resolved_target:
            return logger

    fh = logging.FileHandler(log_file, encoding="utf-8")
    fh.setLevel(getattr(logging, level.upper(), logging.DEBUG))
    fh.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    )
    logger.addHandler(fh)
    return logger
