"""Offline video benchmark runner for measuring FPS, latency, and gesture stability."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path
import time

import cv2
import numpy as np

from gesture_engine import GestureEngine
from hand_tracker import HandTracker
from telemetry import TelemetryTracker


def run_benchmark(video_path: Path | None, synthetic_frames: int = 30) -> dict[str, object]:
    """Run HandTracker + GestureEngine on a video file or synthetic frames."""
    tracker = HandTracker()
    engine = GestureEngine()
    telemetry = TelemetryTracker(window_size=max(60, synthetic_frames))

    cap: cv2.VideoCapture | None = None
    try:
        if video_path is not None:
            if not video_path.is_file():
                raise FileNotFoundError(f"Benchmark video not found: '{video_path}'")
            cap = cv2.VideoCapture(str(video_path))
            if not cap.isOpened():
                raise OSError(f"Could not open benchmark video: '{video_path}'")

        frame_idx = 0
        while True:
            t_start = time.perf_counter()
            if cap is not None:
                ok, frame = cap.read()
                if not ok:
                    break
            else:
                if frame_idx >= synthetic_frames:
                    break
                frame = np.zeros((480, 640, 3), dtype=np.uint8)
            frame_idx += 1

