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

            detection = tracker.detect(frame)
            state = engine.update(
                detection.points,
                has_hand_detection=detection.points is not None or detection.confidence > 0,
            )
            frame_ms = (time.perf_counter() - t_start) * 1000.0
            telemetry.record_frame(
                frame_ms=frame_ms,
                inference_ms=detection.inference_ms,
                hand_detected=detection.points is not None,
                debounce_rejected=state.debounce_rejected,
                raw_point=state.raw_point,
                smoothed_point=state.smoothed_point,
            )
    finally:
        if cap is not None:
            cap.release()
        tracker.close()

    json_path = telemetry.export_json()
    csv_path = telemetry.export_csv()
    return {
        "snapshot": asdict(telemetry.snapshot()),
        "json_path": str(json_path),
        "csv_path": str(csv_path),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Offline Air Drawing Studio benchmark.")
    parser.add_argument(
        "--video",
        type=Path,
        default=None,
        help="Optional .mp4 path. If omitted, runs synthetic frames to benchmark baseline overhead.",
    )
    parser.add_argument(
        "--frames",
        type=int,
        default=30,
        help="Number of synthetic frames when --video is omitted (default: 30).",
    )
    args = parser.parse_args()

    result = run_benchmark(args.video, synthetic_frames=max(1, args.frames))
    print(json.dumps(result, indent=2))
