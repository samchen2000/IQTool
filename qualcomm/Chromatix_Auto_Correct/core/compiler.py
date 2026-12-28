"""Qualcomm Chromatix 7 ParameterParser CLI compiler wrapper."""

from __future__ import annotations

import logging
import shutil
import subprocess
from pathlib import Path

from core.config_loader import AppConfig

logger = logging.getLogger("iq_cli.compiler")


class CompilerError(RuntimeError):
    """Raised when `ParameterParser` fails to compile XML into a `.bin` tuning file."""


class ParameterParserCompiler:
    """Wraps Qualcomm `ParameterParser` to compile Chromatix 7 XML into tuned `.bin`."""

    def __init__(self, config: AppConfig) -> None:
        self.config = config

    @property
    def output_bin_path(self) -> Path:
        return self.config.host.output_bin_dir / self.config.target.sensor_bin_name

    def build(self, module: str | None = None) -> Path:
        """Compile Chromatix 7 XML project into the target `.bin` file.

        Executes:
            ParameterParser "<out_bin>" r "<project_dir>" [-m"<module>"] -n"<project_name>"
        """
        parser_bin = self.config.host.parameter_parser_bin
        project_dir = self.config.host.chromatix_project_dir
        out_bin = self.output_bin_path
        out_bin.parent.mkdir(parents=True, exist_ok=True)

        if not parser_bin.is_file():
            raise CompilerError(
                f"找不到 ParameterParser 執行檔：{parser_bin}（請檢查 config.yaml）"
            )
        if not project_dir.is_dir():
            raise CompilerError(
                f"找不到 Chromatix 專案目錄：{project_dir}（請檢查 config.yaml）"
            )

        cmd: list[str] = [
            str(parser_bin),
            str(out_bin),
            "r",
            str(project_dir),
        ]
        if module:
            cmd.append(f"-m{module}")
        cmd.append(f"-n{self.config.host.project_name}")

        logger.info("執行 ParameterParser：%s", " ".join(cmd))
        try:
            proc = subprocess.run(
                cmd,
                check=True,
                capture_output=True,
                text=True,
            )
        except subprocess.CalledProcessError as exc:
            stderr_tail = (exc.stderr or exc.stdout or "").strip()[-400:]
            logger.error("ParameterParser 編譯失敗 (rc=%s):\n%s", exc.returncode, stderr_tail)
            raise CompilerError(
                f"ParameterParser 編譯失敗 (exit={exc.returncode})：{stderr_tail}"
            ) from exc
        except OSError as exc:
            raise CompilerError(f"無法執行 ParameterParser：{exc}") from exc

        logger.debug("ParameterParser stdout:\n%s", proc.stdout)
        if not out_bin.is_file() or out_bin.stat().st_size == 0:
            raise CompilerError(f"編譯完成但未產出有效的 .bin 檔案：{out_bin}")

        # Backup baseline .bin if not yet present
        baseline_bin = self.config.host.backup_dir / "baseline" / out_bin.name
        if not baseline_bin.exists():
            baseline_bin.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(out_bin, baseline_bin)
            logger.info("已保存初始 Baseline .bin：%s", baseline_bin)

        return out_bin
