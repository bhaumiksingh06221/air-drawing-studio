"""Safe PNG and MP4 export manager with privacy defaults and disk/time guards."""

from __future__ import annotations

from pathlib import Path
import time

import cv2
import numpy as np

from canvas import Canvas
import config
import security


class ExportManager:
    """Handles timestamped PNG exports and bounded MP4 session recordings."""

    def __init__(
        self,
        exports_dir: Path = config.EXPORTS_DIR,
        max_recording_seconds: int = config.MAX_RECORDING_SECONDS,
        min_free_disk_mb: int = config.MIN_FREE_DISK_MB,
    ) -> None:
        self.exports_dir = exports_dir
        self.max_recording_seconds = max_recording_seconds
        self.min_free_disk_mb = min_free_disk_mb

        self._writer: cv2.VideoWriter | None = None
        self._recording_path: Path | None = None
        self._recording_start_ts: float | None = None

    @property
    def is_recording(self) -> bool:
        return self._writer is not None

    @property
    def recording_elapsed(self) -> float:
        if self._recording_start_ts is None:
            return 0.0
        return max(0.0, time.monotonic() - self._recording_start_ts)

    def save_png(
        self,
        canvas: Canvas,
        composite_frame: np.ndarray | None = None,
