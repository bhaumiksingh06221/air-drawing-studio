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
        canvas_only: bool = config.DEFAULT_EXPORT_CANVAS_ONLY,
    ) -> Path:
        """Save drawing as a timestamped PNG (transparent canvas-only by default)."""
        security.check_disk_space(self.exports_dir, self.min_free_disk_mb)
        prefix = "drawing_canvas" if canvas_only else "drawing_composite"
        out_path = security.safe_export_path(self.exports_dir, prefix, "png")

        if canvas_only or composite_frame is None:
            image = canvas.to_transparent_png()
        else:
            image = composite_frame

        if not cv2.imwrite(str(out_path), image):
            raise OSError(f"Failed to write PNG to '{out_path}'.")
        return out_path

    def start_recording(self, width: int, height: int, fps: float = 20.0) -> Path:
        """Start an MP4 recording with disk-space verification."""
        if self._writer is not None:
            return self._recording_path  # type: ignore[return-value]

        security.check_disk_space(self.exports_dir, self.min_free_disk_mb)
        out_path = security.safe_export_path(self.exports_dir, "session", "mp4")

        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(str(out_path), fourcc, fps, (width, height))
        if not writer.isOpened():
            writer.release()
            raise OSError(f"Could not open VideoWriter for '{out_path}'.")

        self._writer = writer
        self._recording_path = out_path
        self._recording_start_ts = time.monotonic()
        return out_path

    def write_frame(self, frame: np.ndarray) -> bool:
        """Write a frame if recording; auto-stop if max_recording_seconds is reached."""
        if self._writer is None:
            return False

        if self.recording_elapsed >= self.max_recording_seconds:
            self.stop_recording()
            return False

        self._writer.write(frame)
        return True

    def stop_recording(self) -> Path | None:
        """Stop active recording and return the saved file path."""
        if self._writer is None:
            return None

        self._writer.release()
        saved_path = self._recording_path
        self._writer = None
        self._recording_path = None
        self._recording_start_ts = None
        return saved_path
