"""Phase 2 reserved C ABI DLL bridge foundation using ctypes.

Design contract:
- External 64-bit Windows DLLs live outside the PyInstaller onefile executable
  (default: `<exe_dir>/plugins/dll/`) alongside a JSON manifest describing exported symbols.
- All ctypes pointer marshaling, `argtypes`/`restype`, contiguous buffer validation,
  thread locking, and error-code translation stay strictly inside this module.
"""

from __future__ import annotations

import ctypes
import json
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from iq_ap.core.image_buffer import ImageBuffer
from iq_ap.core.operator_base import ImageOperator, ParamSpec
from iq_ap.utils.paths import plugins_dll_dir


class NativeDllError(RuntimeError):
    """Raised when loading or invoking a native DLL fails."""


@dataclass(frozen=True)
class DllPluginSpec:
    """Descriptor loaded from `<plugin>.dll.json` for external C ABI image operators."""

    op_id: str
    display_name: str
    dll_path: Path
    function_name: str
    category: str = "Native DLL"
    supports_linear_rgb: bool = False
    params: list[ParamSpec] = field(default_factory=list)


class NativeDllOperator(ImageOperator):
    """Wraps a C ABI DLL function as a standard IQ_AP ImageOperator.

    Expected default C ABI signature (Phase 2 customizable):
        int process_rgb_f32(
            const float* src,
            float* dst,
            int width,
            int height,
            int channels,
            const char* params_json
        );
    Returns 0 on success, non-zero error code on failure.
    """

    def __init__(self, spec: DllPluginSpec) -> None:
        self.spec = spec
        self.op_id = spec.op_id
        self.display_name = spec.display_name
        self.category = spec.category
        self.supports_linear_rgb = spec.supports_linear_rgb
        self._lock = threading.Lock()
        self._lib: ctypes.CDLL | None = None
        self._func: Any = None

    def param_specs(self) -> list[ParamSpec]:
        return list(self.spec.params)

    def _ensure_loaded(self) -> Any:
        if self._func is not None:
            return self._func
        if not self.spec.dll_path.exists():
            raise NativeDllError(f"DLL not found: {self.spec.dll_path}")
        try:
            lib = ctypes.CDLL(str(self.spec.dll_path))
            func = getattr(lib, self.spec.function_name)
        except OSError as exc:
            raise NativeDllError(f"Failed to load DLL '{self.spec.dll_path}': {exc}") from exc
        except AttributeError as exc:
            raise NativeDllError(
                f"Symbol '{self.spec.function_name}' not found in '{self.spec.dll_path}'"
            ) from exc

        func.argtypes = [
            ctypes.POINTER(ctypes.c_float),
            ctypes.POINTER(ctypes.c_float),
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_char_p,
        ]
        func.restype = ctypes.c_int
        self._lib = lib
        self._func = func
        return func

    def apply(self, image: ImageBuffer, params: dict[str, Any]) -> ImageBuffer:
        p = self.sanitize_params(params)
        func = self._ensure_loaded()

        src = np.ascontiguousarray(image.data, dtype=np.float32)
        dst = np.empty_like(src, dtype=np.float32)
        params_bytes = json.dumps(p, sort_keys=True).encode("utf-8")

        src_ptr = src.ctypes.data_as(ctypes.POINTER(ctypes.c_float))
        dst_ptr = dst.ctypes.data_as(ctypes.POINTER(ctypes.c_float))

        with self._lock:
            rc = int(
                func(src_ptr, dst_ptr, image.width, image.height, image.channels, params_bytes)
            )

        if rc != 0:
            raise NativeDllError(
                f"Native DLL '{self.spec.op_id}' ({self.spec.function_name}) returned error code {rc}"
            )
        return image.clone(data=dst)


def discover_dll_plugins(plugin_dir: Path | None = None) -> list[DllPluginSpec]:
    """Scan the external plugins directory for `*.dll.json` manifests (Phase 2 hook)."""
    base = plugin_dir or plugins_dll_dir()
    if not base.exists():
        return []

    specs: list[DllPluginSpec] = []
    for manifest_path in sorted(base.glob("*.dll.json")):
        try:
            raw = json.loads(manifest_path.read_text(encoding="utf-8"))
            dll_file = (manifest_path.parent / raw["dll"]).resolve()
            param_specs = [
                ParamSpec(
                    name=ps["name"],
                    label=ps.get("label", ps["name"]),
                    param_type=ps.get("param_type", "float"),
                    default=ps["default"],
                    min_val=ps.get("min_val"),
                    max_val=ps.get("max_val"),
                    step=ps.get("step"),
                    choices=tuple(ps["choices"]) if ps.get("choices") else None,
                )
                for ps in raw.get("params", [])
            ]
            specs.append(
                DllPluginSpec(
                    op_id=str(raw["op_id"]),
                    display_name=str(raw.get("display_name", raw["op_id"])),
                    dll_path=dll_file,
                    function_name=str(raw["function_name"]),
                    category=str(raw.get("category", "Native DLL")),
                    supports_linear_rgb=bool(raw.get("supports_linear_rgb", False)),
                    params=param_specs,
                )
            )
        except (KeyError, ValueError, OSError):
            continue
    return specs
