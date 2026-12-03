"""Path resolution helpers compatible with development mode and PyInstaller --onefile."""

from __future__ import annotations

import sys
from pathlib import Path


def is_frozen() -> bool:
    """Return True when running inside a PyInstaller frozen executable."""
    return bool(getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"))


def bundle_root() -> Path:
    """Return the root directory for bundled read-only resources."""
    if is_frozen():
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    # src/iq_ap/utils/paths.py -> project root is 3 levels above src/
    return Path(__file__).resolve().parents[3]


def resource_path(*parts: str) -> Path:
    """Resolve a path inside the bundled `resources/` directory."""
    return bundle_root() / "resources" / Path(*parts)


def app_base_dir() -> Path:
    """Return the external writable base directory (next to .exe when frozen)."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[3]


def plugins_dll_dir() -> Path:
    """Return the external directory for Phase 2 native DLL plugins."""
    return app_base_dir() / "plugins" / "dll"
