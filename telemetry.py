"""Real-time CV & UX telemetry collector with frame-free local export."""

from __future__ import annotations

from collections import deque
from dataclasses import asdict, dataclass
import csv
import json
import math
from pathlib import Path

import config
import security


@dataclass(frozen=True)
class TelemetrySnapshot:
    """Aggregated performance, tracking, and gesture stability metrics."""

    total_frames: int
    fps: float
    avg_frame_ms: float
    avg_inference_ms: float
    hand_drop_rate_pct: float
    debounce_rejections: int
    avg_jitter_px: float


class TelemetryTracker:
    """Collects rolling performance and gesture quality metrics without storing frames."""

    def __init__(self, window_size: int = 60) -> None:
        self._frame_times_ms: deque[float] = deque(maxlen=window_size)
        self._inference_times_ms: deque[float] = deque(maxlen=window_size)
        self._jitter_samples_px: deque[float] = deque(maxlen=window_size)

        self.total_frames = 0
        self.dropped_hand_frames = 0
        self.debounce_rejections = 0

    def record_frame(
        self,
        frame_ms: float,
        inference_ms: float,
        hand_detected: bool,
        debounce_rejected: bool,
        raw_point: tuple[int, int] | None,
        smoothed_point: tuple[int, int] | None,
    ) -> None:
        """Record telemetry for a single processed frame."""
        self.total_frames += 1
        self._frame_times_ms.append(max(0.0, frame_ms))
        self._inference_times_ms.append(max(0.0, inference_ms))

        if not hand_detected:
            self.dropped_hand_frames += 1
        if debounce_rejected:
            self.debounce_rejections += 1
        if raw_point is not None and smoothed_point is not None:
            jitter = math.hypot(
                raw_point[0] - smoothed_point[0],
                raw_point[1] - smoothed_point[1],
            )
            self._jitter_samples_px.append(jitter)

    def snapshot(self) -> TelemetrySnapshot:
        """Compute current rolling and cumulative metrics."""
        avg_frame_ms = (
            sum(self._frame_times_ms) / len(self._frame_times_ms)
            if self._frame_times_ms
            else 0.0
        )
        fps = (1000.0 / avg_frame_ms) if avg_frame_ms > 0 else 0.0
        avg_inf_ms = (
            sum(self._inference_times_ms) / len(self._inference_times_ms)
            if self._inference_times_ms
            else 0.0
        )
        drop_pct = (
            (self.dropped_hand_frames / self.total_frames) * 100.0
            if self.total_frames > 0
            else 0.0
        )
        avg_jitter = (
            sum(self._jitter_samples_px) / len(self._jitter_samples_px)
            if self._jitter_samples_px
            else 0.0
        )
        return TelemetrySnapshot(
            total_frames=self.total_frames,
            fps=round(fps, 2),
            avg_frame_ms=round(avg_frame_ms, 2),
            avg_inference_ms=round(avg_inf_ms, 2),
            hand_drop_rate_pct=round(drop_pct, 2),
            debounce_rejections=self.debounce_rejections,
            avg_jitter_px=round(avg_jitter, 2),
        )

    def export_json(self, output_dir: Path = config.BENCHMARKS_DIR) -> Path:
        """Write current telemetry snapshot to a timestamped JSON file."""
        path = security.safe_export_path(output_dir, "telemetry", "json")
        path.write_text(json.dumps(asdict(self.snapshot()), indent=2), encoding="utf-8")
        return path

    def export_csv(self, output_dir: Path = config.BENCHMARKS_DIR) -> Path:
        """Write current telemetry snapshot to a timestamped CSV file."""
        path = security.safe_export_path(output_dir, "telemetry", "csv")
        data = asdict(self.snapshot())
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(data.keys()))
            writer.writeheader()
            writer.writerow(data)
        return path
