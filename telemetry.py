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
