"""Application entry point for IQ_AP desktop GUI."""

from __future__ import annotations

import sys

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from iq_ap.ui.main_window import MainWindow


def _apply_dark_palette(app: QApplication) -> None:
    app.setStyle("Fusion")
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(34, 37, 42))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(235, 238, 245))
    palette.setColor(QPalette.ColorRole.Base, QColor(24, 26, 30))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(42, 46, 52))
    palette.setColor(QPalette.ColorRole.Text, QColor(235, 238, 245))
    palette.setColor(QPalette.ColorRole.Button, QColor(48, 52, 60))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(235, 238, 245))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(42, 130, 218))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(255, 255, 255))
    app.setPalette(palette)


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("IQ_AP")
    _apply_dark_palette(app)

    window = MainWindow()
    window.show()
    return int(app.exec())


if __name__ == "__main__":
    raise SystemExit(main())
