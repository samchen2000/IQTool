"""ADB bridge for QCS6490 (Yocto) deployment, qmmf-server control, and log guard."""

from __future__ import annotations

import logging
import re
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from core.config_loader import AppConfig

logger = logging.getLogger("iq_cli.adb_bridge")

_CAMX_ERROR_PATTERN = re.compile(
    r"(CamX.*(?:ERROR|FAIL|FATAL|Crash)|CHI.*(?:ERROR|FAIL|FATAL)|"
    r"Failed to load.*tuned|segfault|core-dump)",
    re.IGNORECASE,
)


class ADBBridgeError(RuntimeError):
    """Raised on ADB transport, deployment, or qmmf-server startup failure."""


@dataclass(frozen=True)
class DeployResult:
    """Outcome summary of deploying a `.bin` file to the Yocto target."""

    bin_path: Path
    remote_path: str
    service_active: bool
    journal_ok: bool
    error_lines: list[str]


class YoctoADBBridge:
    """Controls QCS6490 Yocto device via ADB (remount, push tuned.bin, restart qmmf-server)."""

    def __init__(self, config: AppConfig) -> None:
        self.config = config

    def _adb_prefix(self) -> list[str]:
        cmd = ["adb"]
        if self.config.target.adb_serial:
            cmd.extend(["-s", self.config.target.adb_serial])
        return cmd

    def _run_adb(self, args: list[str], *, timeout: float = 30.0) -> str:
        cmd = [*self._adb_prefix(), *args]
        logger.debug("執行 ADB：%s", " ".join(cmd))
        try:
            proc = subprocess.run(
                cmd,
                check=True,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            return proc.stdout.strip()
        except subprocess.CalledProcessError as exc:
            detail = (exc.stderr or exc.stdout or "").strip()[-300:]
            logger.error("ADB 失敗 (%s): %s", " ".join(cmd), detail)
            raise ADBBridgeError(f"ADB 指令失敗 ({' '.join(args)})：{detail}") from exc
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ADBBridgeError(f"ADB 執行異常 ({' '.join(args)})：{exc}") from exc

    def list_devices(self) -> list[str]:
        """Return connected ADB device serials in `device` state."""
        out = self._run_adb(["devices"])
        devices: list[str] = []
        for line in out.splitlines()[1:]:
            parts = line.strip().split()
            if len(parts) >= 2 and parts[1] == "device":
                devices.append(parts[0])
        return devices

    def check_service_status(self) -> tuple[bool, str]:
        """Check whether `qmmf-server` is active (running) on the Yocto target."""
        svc = self.config.target.service_name
        try:
            out = self._run_adb(["shell", f"systemctl is-active {svc}"])
            return out.strip() == "active", out.strip()
        except ADBBridgeError as exc:
            return False, str(exc)

    def ensure_rw_root(self) -> None:
        """Remount Yocto root filesystem as read-write when enabled in config."""
        if self.config.target.remount_rw:
            self._run_adb(["shell", "mount -o remount,rw /"])

    def monitor_journal_errors(self, duration_sec: float | None = None) -> list[str]:
        """Wait briefly after service restart and scan `journalctl` for CamX/CHI load errors."""
        wait_s = (
            duration_sec
            if duration_sec is not None
            else self.config.target.journal_monitor_sec
        )
        if wait_s > 0:
            time.sleep(wait_s)

        svc = self.config.target.service_name
        out = self._run_adb(
            ["shell", f"journalctl -u {svc} -n 60 --no-pager"],
            timeout=15.0,
        )
        errors = [
            line.strip()
            for line in out.splitlines()
            if _CAMX_ERROR_PATTERN.search(line)
        ]
        return errors

    def deploy_bin(self, bin_path: str | Path, *, monitor: bool = True) -> DeployResult:
        """Stop `qmmf-server`, push `.bin` to `/usr/lib/camera/`, restart, and verify logs."""
        local_bin = Path(bin_path).resolve()
        if not local_bin.is_file():
            raise ADBBridgeError(f"找不到要部署的 .bin 檔案：{local_bin}")

        svc = self.config.target.service_name
        remote_dir = self.config.target.camera_lib_path.rstrip("/")
        remote_path = f"{remote_dir}/{self.config.target.sensor_bin_name}"

        self.ensure_rw_root()
        self._run_adb(["shell", f"systemctl stop {svc}"])
        self._run_adb(["push", str(local_bin), remote_path])
        self._run_adb(["shell", f"sync && systemctl start {svc}"])

        error_lines: list[str] = []
        if monitor:
            error_lines = self.monitor_journal_errors()

        active, status_txt = self.check_service_status()
        logger.info(
            "部署完成：%s -> %s | service=%s (%s) | journal_errors=%d",
            local_bin.name,
            remote_path,
            active,
            status_txt,
            len(error_lines),
        )
        return DeployResult(
            bin_path=local_bin,
            remote_path=remote_path,
            service_active=active,
            journal_ok=len(error_lines) == 0,
            error_lines=error_lines,
        )

    def pull_file(self, remote_path: str, local_path: str | Path) -> Path:
        """Pull a captured frame or file from the Yocto target to Host PC."""
        dst = Path(local_path).resolve()
        dst.parent.mkdir(parents=True, exist_ok=True)
        self._run_adb(["pull", remote_path, str(dst)])
        return dst

    def run_shell(self, shell_cmd: str, *, timeout: float = 30.0) -> str:
        """Execute a shell command on the Yocto target via `adb shell`."""
        return self._run_adb(["shell", shell_cmd], timeout=timeout)
