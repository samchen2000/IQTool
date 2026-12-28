"""Background QThread runner that invokes `iq_cli.py` without blocking the PySide6 UI."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from PySide6.QtCore import QThread, Signal


class CLIRunnerThread(QThread):
    """Executes `iq_cli.py` subcommands asynchronously and returns parsed JSON or text."""

    completed = Signal(int, object, str)  # (returncode, parsed_json_or_None, raw_output)

    def __init__(
        self,
        cli_script: Path,
        config_path: Path,
        args: list[str],
        parent: object = None,
    ) -> None:
        super().__init__(parent)  # type: ignore[arg-type]
        self._cli_script = cli_script
        self._config_path = config_path
        self._args = args

    def run(self) -> None:
        cmd = [
            sys.executable,
            str(self._cli_script),
            "--config",
            str(self._config_path),
            *self._args,
        ]
        try:
            proc = subprocess.run(
                cmd,
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            stdout = (proc.stdout or "").strip()
            stderr = (proc.stderr or "").strip()
            raw = stdout if stdout else stderr
            parsed: Any = None
            if stdout:
                try:
                    parsed = json.loads(stdout)
                except json.JSONDecodeError:
                    parsed = None
            if proc.returncode != 0 and stderr and stderr not in raw:
                raw = f"{raw}\n{stderr}".strip()
            self.completed.emit(proc.returncode, parsed, raw)
        except Exception as exc:  # noqa: BLE001
            self.completed.emit(1, None, f"無法執行 iq_cli.py：{exc}")
