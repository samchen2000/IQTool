"""iq_cli.py — QCS6490 (Qualcomm Linux / Yocto) Chromatix 7 Automated IQ Tuning CLI.

Follows AGENTS.md guardrails:
- Uses `click` for CLI and `lxml` (via `core.xml_editor`) for XML editing.
- Keeps terminal output concise (supports `--json`); detailed logs go to `./logs/iq_cli.log`.
- Enforces `profiles/limits.yaml` bounds, baseline backup, MTF50 drop guard, and auto-rollback.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import click

from core.adb_bridge import ADBBridgeError, YoctoADBBridge
from core.capture_eval import CaptureEvalError, CaptureEvaluator
from core.compiler import CompilerError, ParameterParserCompiler
from core.config_loader import AppConfig, LimitsConfig, load_config, load_limits, setup_logging
from core.xml_editor import ChromatixXMLEditor, LimitsGuardError, XMLEditorError


class CLIContext:
    """Shared runtime objects passed across Click subcommands."""

    def __init__(self, config_path: Path) -> None:
        self.config: AppConfig = load_config(config_path)
        self.limits: LimitsConfig = load_limits(self.config.host.limits_file)
        self.logger = setup_logging(self.config.logging.log_file, self.config.logging.level)
        self.editor = ChromatixXMLEditor(
            project_dir=self.config.host.chromatix_project_dir,
            backup_dir=self.config.host.backup_dir,
            limits=self.limits,
        )
        self.compiler = ParameterParserCompiler(self.config)
        self.adb = YoctoADBBridge(self.config)
        self.evaluator = CaptureEvaluator(self.config, self.adb)


def _emit(payload: dict[str, Any], text_lines: list[str], as_json: bool) -> None:
    if as_json:
        click.echo(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for line in text_lines:
            click.echo(line)


def _parse_key_value(param_expr: str) -> tuple[str, float]:
    if "=" not in param_expr:
        raise click.BadParameter(
            f"參數格式錯誤：'{param_expr}'，請使用 key=value（例如 denoise_weight=0.75）。"
        )
    key, raw_val = param_expr.split("=", 1)
    key = key.strip()
    try:
        val = float(raw_val.strip())
    except ValueError as exc:
        raise click.BadParameter(f"參數數值必須為數字：'{raw_val}'") from exc
    return key, val


def _parse_grid_range(range_expr: str) -> list[float]:
    parts = [p.strip() for p in range_expr.split(":")]
    if len(parts) != 3:
        raise click.BadParameter(
            f"網格範圍格式錯誤：'{range_expr}'，請使用 start:stop:step（例如 0.50:0.90:0.05）。"
        )
    start, stop, step = float(parts[0]), float(parts[1]), float(parts[2])
    if step <= 0:
        raise click.BadParameter("step 必須大於 0。")
    values: list[float] = []
    cur = start
    while cur <= stop + 1e-9:
        values.append(round(cur, 6))
        cur += step
    if not values:
        raise click.BadParameter(f"網格範圍 '{range_expr}' 未產生任何測試點。")
    return values


def _deploy_with_auto_rollback(
    ctx: CLIContext, bin_path: Path, monitor: bool = True
) -> dict[str, Any]:
    """Deploy `.bin` to target; if CamX/CHI crash detected, immediately rollback to baseline."""
    res = ctx.adb.deploy_bin(bin_path, monitor=monitor)
    if not res.service_active or not res.journal_ok:
        ctx.logger.error(
            "偵測到 qmmf-server 異常或 CamX/CHI 錯誤，觸發自動還原 Baseline！errors=%s",
            res.error_lines,
        )
        baseline_bin = ctx.config.host.backup_dir / "baseline" / ctx.config.target.sensor_bin_name
        rolled_back = False
        if baseline_bin.is_file():
            ctx.adb.deploy_bin(baseline_bin, monitor=False)
            rolled_back = True
        try:
            ctx.editor.rollback("baseline")
        except XMLEditorError:
            pass
        raise ADBBridgeError(
            f"部署後偵測到 CamX/CHI 異常或服務未啟動（已自動還原={rolled_back}）："
            f"{' | '.join(res.error_lines[:3])}"
        )
    return {
        "bin_path": str(res.bin_path),
        "remote_path": res.remote_path,
        "service_active": res.service_active,
        "journal_ok": res.journal_ok,
    }


@click.group(help="QCS6490 (Qualcomm Linux / Yocto) Chromatix 7 自動化 IQ 調校工具")
@click.option(
    "--config",
    "config_path",
    type=click.Path(dir_okay=False, path_type=Path),
    default=Path("config.yaml"),
    show_default=True,
    help="全域設定檔路徑 (config.yaml)",
)
@click.pass_context
def cli(click_ctx: click.Context, config_path: Path) -> None:
    """Initialize CLI context from `config.yaml` and `profiles/limits.yaml`."""
    try:
        click_ctx.obj = CLIContext(config_path)
    except Exception as exc:  # noqa: BLE001
        click.echo(f"[ERROR] 初始化失敗：{exc}", err=True)
        sys.exit(1)


@cli.command("inspect", help="精準查詢特定模組與區間的 Chromatix XML 參數（低 Token 消耗）")
@click.option("--module", required=True, help="ISP 模組名稱（例如 ynr10_ope）")
@click.option("--gain", default=None, help="Gain 區間（例如 800-1600）")
@click.option("--lux", default=None, help="Lux 區間（例如 100-300）")
@click.option("--param", "param_name", default=None, help="只查詢單一參數名稱")
@click.option("--json", "as_json", is_flag=True, help="以 JSON 格式輸出")
@click.pass_obj
def cmd_inspect(
    ctx: CLIContext,
    module: str,
    gain: str | None,
    lux: str | None,
    param_name: str | None,
    as_json: bool,
) -> None:
    """Inspect current XML parameter values for a module and optional trigger range."""
    trigger_range = gain or lux
    try:
        info = ctx.editor.inspect_module(
            module=module, trigger_range=trigger_range, param_name=param_name
        )
    except XMLEditorError as exc:
        click.echo(f"[ERROR] {exc}", err=True)
        sys.exit(1)

    lines = [
        f"Module: {info['module']} ({Path(info['xml_file']).name}) | "
        f"Trigger: {info['trigger_type']}"
    ]
    for entry in info["entries"]:
        kv = ", ".join(f"{k}={v}" for k, v in entry["values"].items())
        lines.append(f"  [{entry['range']}] {kv}")
    if not info["entries"]:
        lines.append("  (無符合條件之節點)")
    _emit(info, lines, as_json)


@cli.command("set", help="修改單一 ISP 參數（自動備份 + 安全邊界檢查），可搭配 --apply 編譯部署")
@click.option("--module", required=True, help="ISP 模組名稱（例如 ynr10_ope）")
@click.option("--gain", default=None, help="Gain 區間（例如 800-1600）")
@click.option("--lux", default=None, help="Lux 區間（例如 100-300）")
@click.option(
    "--param",
    "param_expr",
    required=True,
    help="參數設定 key=value（例如 denoise_weight=0.75）",
)
@click.option("--apply", "do_apply", is_flag=True, help="修改後立即編譯 .bin 並部署至開發板")
@click.option("--dry-run", is_flag=True, help="僅檢查邊界與節點，不實際寫入 XML")
@click.option("--json", "as_json", is_flag=True, help="以 JSON 格式輸出")
@click.pass_obj
def cmd_set(
    ctx: CLIContext,
    module: str,
    gain: str | None,
    lux: str | None,
    param_expr: str,
    do_apply: bool,
    dry_run: bool,
    as_json: bool,
) -> None:
    """Set a single ISP parameter within a trigger interval."""
    trigger_range = gain or lux
    if not trigger_range:
        click.echo("[ERROR] 請指定 --gain 或 --lux 區間（例如 --gain 800-1600）。", err=True)
        sys.exit(2)

    param_name, val = _parse_key_value(param_expr)
    try:
        mod_res = ctx.editor.set_parameter(
            module=module,
            trigger_range=trigger_range,
            param_name=param_name,
            value=val,
            dry_run=dry_run,
        )
        payload: dict[str, Any] = {
            "status": "dry_run" if dry_run else "updated",
            "module": mod_res.module,
            "trigger_range": mod_res.trigger_range,
            "param": mod_res.param_name,
            "old_value": mod_res.old_value,
            "new_value": mod_res.new_value,
            "updated_nodes": mod_res.updated_nodes,
            "backup_path": str(mod_res.backup_path),
        }
        lines = [
            f"[OK] {mod_res.module}[{mod_res.trigger_range}].{mod_res.param_name}: "
            f"{mod_res.old_value} -> {mod_res.new_value} (nodes={mod_res.updated_nodes})"
        ]

        if do_apply and not dry_run:
            bin_path = ctx.compiler.build(module=module)
            deploy_info = _deploy_with_auto_rollback(ctx, bin_path, monitor=True)
            payload["deploy"] = deploy_info
            lines.append(
                f"[DEPLOYED] {deploy_info['remote_path']} | "
                f"qmmf-server=active | journal_ok={deploy_info['journal_ok']}"
            )
    except (LimitsGuardError, XMLEditorError, CompilerError, ADBBridgeError) as exc:
        click.echo(f"[ERROR] {exc}", err=True)
        sys.exit(1)

    _emit(payload, lines, as_json)


@cli.command("build", help="呼叫 Qualcomm ParameterParser 編譯 Chromatix XML 為 .bin")
@click.option("--module", default=None, help="指定單一模組（可選）")
@click.option("--json", "as_json", is_flag=True, help="以 JSON 格式輸出")
@click.pass_obj
def cmd_build(ctx: CLIContext, module: str | None, as_json: bool) -> None:
    """Compile Chromatix 7 XML project into tuned `.bin`."""
    try:
        bin_path = ctx.compiler.build(module=module)
    except CompilerError as exc:
        click.echo(f"[ERROR] {exc}", err=True)
        sys.exit(1)

    payload = {"status": "built", "bin_path": str(bin_path), "size_bytes": bin_path.stat().st_size}
    _emit(payload, [f"[OK] 編譯完成：{bin_path} ({payload['size_bytes']} bytes)"], as_json)


@cli.command("deploy", help="部署 .bin 至 Yocto /usr/lib/camera/ 並重啟 qmmf-server")
@click.option(
    "--bin",
    "bin_path",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    default=None,
    help="指定 .bin 路徑（預設使用 build_out 中的目標檔）",
)
@click.option("--no-monitor", is_flag=True, help="略過重啟後 3 秒 journalctl 檢查")
@click.option("--json", "as_json", is_flag=True, help="以 JSON 格式輸出")
@click.pass_obj
def cmd_deploy(ctx: CLIContext, bin_path: Path | None, no_monitor: bool, as_json: bool) -> None:
    """Push `.bin` to Yocto target and restart `qmmf-server` with crash monitoring."""
    target_bin = bin_path or ctx.compiler.output_bin_path
    try:
        info = _deploy_with_auto_rollback(ctx, target_bin, monitor=not no_monitor)
    except ADBBridgeError as exc:
        click.echo(f"[ERROR] {exc}", err=True)
        sys.exit(1)

    _emit(
        {"status": "deployed", **info},
        [
            f"[OK] 已部署 {info['remote_path']} | "
            f"qmmf-server=active | journal_ok={info['journal_ok']}"
        ],
        as_json,
    )


@cli.command("eval", help="在目標板拍圖（或評估指定本機影像）並計算 SNR / MTF50 報表")
@click.option("--tag", required=True, help="本次評估標籤（例如 baseline 或 iter1_ynr_0.75）")
@click.option("--compare-baseline", is_flag=True, help="與 Baseline 報表進行差異比對")
@click.option(
    "--image",
    "image_path",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    default=None,
    help="離線模式：直接評估指定本機影像檔（略過板端拍圖）",
)
@click.option("--json", "as_json", is_flag=True, help="以 JSON 格式輸出")
@click.pass_obj
def cmd_eval(
    ctx: CLIContext,
    tag: str,
    compare_baseline: bool,
    image_path: Path | None,
    as_json: bool,
) -> None:
    """Capture or load an image and compute objective SNR & MTF50 metrics."""
    try:
        report = ctx.evaluator.evaluate(
            tag=tag, image_path=image_path, compare_baseline=compare_baseline
        )
    except (CaptureEvalError, ADBBridgeError) as exc:
        click.echo(f"[ERROR] {exc}", err=True)
        sys.exit(1)

    lines = [
        f"[EVAL] tag={report.tag} | SNR={report.snr_db:.2f} dB | "
        f"MTF50={report.mtf50_cy_px:.4f} cy/px"
    ]
    if compare_baseline and report.baseline_snr_db is not None:
        lines.append(
            f"  vs Baseline: SNR {report.baseline_snr_db:.2f} -> {report.snr_db:.2f} dB "
            f"({report.snr_delta_db:+.2f} dB) | "
            f"MTF50 {report.baseline_mtf50_cy_px:.4f} -> {report.mtf50_cy_px:.4f} "
            f"({report.mtf_delta_pct:+.1f}%)"
        )
        if report.over_smoothed:
            lines.append("  [WARNING] MTF50 相較 Baseline 下降超過 15%（過度塗抹），建議立即回滾！")
    _emit(report.to_dict(), lines, as_json)


@cli.command("optimize", help="單變量網格搜尋自動尋優（達標停止，MTF 惡化自動 Rollback）")
@click.option("--module", required=True, help="ISP 模組名稱")
@click.option("--gain", default=None, help="Gain 區間（例如 800-1600）")
@click.option("--lux", default=None, help="Lux 區間（例如 100-300）")
@click.option("--param", "param_name", required=True, help="目標參數名稱（例如 denoise_weight）")
@click.option("--range", "range_expr", required=True, help="搜尋區間 start:stop:step")
@click.option("--target-snr", type=float, required=True, help="目標 SNR (dB)")
@click.option("--min-mtf", type=float, required=True, help="最低可接受 MTF50 (cy/px)")
@click.option("--json", "as_json", is_flag=True, help="以 JSON 格式輸出")
@click.pass_obj
def cmd_optimize(
    ctx: CLIContext,
    module: str,
    gain: str | None,
    lux: str | None,
    param_name: str,
    range_expr: str,
    target_snr: float,
    min_mtf: float,
    as_json: bool,
) -> None:
    """Grid-search a single ISP parameter with automatic rollback on MTF degradation."""
    trigger_range = gain or lux
    if not trigger_range:
        click.echo("[ERROR] 請指定 --gain 或 --lux 區間。", err=True)
        sys.exit(2)

    baseline = ctx.evaluator.load_baseline_report()
    if baseline is None:
        click.echo(
            "[ERROR] 尚未建立 Baseline（依據 AGENTS.md 規範，"
            "請先執行 `python iq_cli.py eval --tag baseline`）。",
            err=True,
        )
        sys.exit(1)

    grid_values = _parse_grid_range(range_expr)
    history: list[dict[str, Any]] = []
    best_entry: dict[str, Any] | None = None
    best_snapshot: str = "baseline"

    for idx, val in enumerate(grid_values, start=1):
        tag = f"opt_{module}_{param_name}_{idx}_{val:g}"
        try:
            mod_res = ctx.editor.set_parameter(module, trigger_range, param_name, val)
            bin_path = ctx.compiler.build(module=module)
            _deploy_with_auto_rollback(ctx, bin_path, monitor=True)
            rep = ctx.evaluator.evaluate(tag=tag, compare_baseline=True)
        except (
            LimitsGuardError,
            XMLEditorError,
            CompilerError,
            ADBBridgeError,
            CaptureEvalError,
        ) as exc:
            click.echo(f"[ERROR] 迭代 #{idx} ({val:g}) 失敗：{exc}", err=True)
            break

        failed_mtf = rep.mtf50_cy_px < min_mtf or rep.over_smoothed
        row = {
            "iter": idx,
            "value": val,
            "snr_db": rep.snr_db,
            "mtf50_cy_px": rep.mtf50_cy_px,
            "over_smoothed": rep.over_smoothed,
            "status": "rollback" if failed_mtf else "ok",
        }
        history.append(row)

        if failed_mtf:
            ctx.editor.rollback(best_snapshot)
            rebuilt = ctx.compiler.build(module=module)
            _deploy_with_auto_rollback(ctx, rebuilt, monitor=True)
            break

        if best_entry is None or rep.snr_db > best_entry["snr_db"]:
            best_entry = row
            best_snapshot = mod_res.backup_path.parent.name

        if rep.snr_db >= target_snr:
            break

    payload = {
        "module": module,
        "param": param_name,
        "trigger_range": trigger_range,
        "best": best_entry,
        "iterations": history,
    }
    lines = [f"[OPTIMIZE] {module}.{param_name} ({trigger_range}) 完成 {len(history)} 輪迭代"]
    for item in history:
        lines.append(
            f"  #{item['iter']} val={item['value']:g} | SNR={item['snr_db']:.2f} dB | "
            f"MTF50={item['mtf50_cy_px']:.4f} | {item['status']}"
        )
    if best_entry:
        lines.append(
            f"[BEST] val={best_entry['value']:g} (SNR={best_entry['snr_db']:.2f} dB, "
            f"MTF50={best_entry['mtf50_cy_px']:.4f})"
        )
    _emit(payload, lines, as_json)


@cli.command("rollback", help="還原 XML（並可選擇重新部署 .bin）至 Baseline 或指定備份")
@click.option("--to-baseline", is_flag=True, help="還原至初始 Baseline 備份")
@click.option("--snapshot", default=None, help="指定備份時間戳記資料夾名稱")
@click.option("--deploy", "do_deploy", is_flag=True, help="還原後同步將 Baseline .bin 推回開發板")
@click.option("--json", "as_json", is_flag=True, help="以 JSON 格式輸出")
@click.pass_obj
def cmd_rollback(
    ctx: CLIContext,
    to_baseline: bool,
    snapshot: str | None,
    do_deploy: bool,
    as_json: bool,
) -> None:
    """Restore backed-up XML files and optionally redeploy baseline `.bin`."""
    target_snap = "baseline" if to_baseline or not snapshot else snapshot
    try:
        restored = ctx.editor.rollback(target_snap)
        payload: dict[str, Any] = {
            "status": "rolled_back",
            "snapshot": target_snap,
            "restored_files": [str(p) for p in restored],
        }
        lines = [f"[OK] 已從 '{target_snap}' 還原 {len(restored)} 個 XML 檔案。"]
        if do_deploy:
            bak_bin = ctx.config.host.backup_dir / target_snap / ctx.config.target.sensor_bin_name
            bin_to_push = bak_bin if bak_bin.is_file() else ctx.compiler.build()
            deploy_info = _deploy_with_auto_rollback(ctx, bin_to_push, monitor=True)
            payload["deploy"] = deploy_info
            lines.append(f"[DEPLOYED] 已重新部署 {deploy_info['remote_path']}")
    except (XMLEditorError, CompilerError, ADBBridgeError) as exc:
        click.echo(f"[ERROR] {exc}", err=True)
        sys.exit(1)

    _emit(payload, lines, as_json)


@cli.command("gui", help="啟動 PySide6 圖形化操作介面")
@click.pass_obj
def cmd_gui(ctx: CLIContext) -> None:
    """Launch the PySide6 GUI window bound to the loaded config."""
    from iq_gui import launch_gui

    sys.exit(launch_gui(ctx.config.config_path))


if __name__ == "__main__":
    cli()
