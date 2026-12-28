"""Standalone GUI entry point for QCS6490 Chromatix 7 Automated IQ Tuning Tool."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from gui.main_window import ChromatixMainWindow


def launch_gui(config_path: Path | None = None) -> int:
    """Create the QApplication and display the main Chromatix IQ tuning window."""
    app = QApplication.instance()
    created = app is None
    if app is None:
        app = QApplication(sys.argv)
    app.setApplicationName("QCS6490 Chromatix 7 IQ Auto Correct")
    win = ChromatixMainWindow(config_path=config_path)
    win.show()
    if created:
        return int(app.exec())
    return 0


if __name__ == "__main__":
    raise SystemExit(launch_gui())
