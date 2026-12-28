"""
batch_worker.py
Multi-threaded QThread worker for non-blocking batch ColorChecker CCM analysis
"""
from __future__ import annotations

import os
from typing import List, Tuple
import cv2
import numpy as np
from PyQt6.QtCore import QThread, pyqtSignal

from ccm_engine import AnalysisResult, CCMParams, analyze_colorchecker


class BatchAnalysisWorker(QThread):
    progress = pyqtSignal(int, str)          # (percent, current_filename)
    finishedBatch = pyqtSignal(list)         # List[Tuple[str, AnalysisResult]]
    errorOccurred = pyqtSignal(str)

    def __init__(
        self,
        file_paths: List[str],
        roi_norm_corners: np.ndarray,
        params: CCMParams,
        parent=None,
    ):
        super().__init__(parent)
        self.file_paths = file_paths
        self.roi = roi_norm_corners.copy()
        self.params = params

    def run(self) -> None:
        results: List[Tuple[str, AnalysisResult]] = []
        total = max(len(self.file_paths), 1)
        try:
            for idx, path in enumerate(self.file_paths):
                fname = os.path.basename(path)
                # Use imdecode to support Unicode / Traditional Chinese file paths on Windows
                data = np.fromfile(path, dtype=np.uint8)
                bgr = cv2.imdecode(data, cv2.IMREAD_COLOR)
                if bgr is None:
                    continue
                rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                res = analyze_colorchecker(rgb, self.roi, self.params)
                results.append((fname, res))
                pct = int(((idx + 1) / total) * 100)
                self.progress.emit(pct, fname)
            self.finishedBatch.emit(results)
        except Exception as exc:
            self.errorOccurred.emit(str(exc))
