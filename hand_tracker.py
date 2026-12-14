"""MediaPipe HandLandmarker wrapper with integrity checks and inference timing."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import time

import cv2
import mediapipe as mp
import numpy as np

import config
import security

HAND_CONNECTIONS: list[tuple[int, int]] = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17),
]


@dataclass(frozen=True)
class HandDetectionResult:
    """Structured output for a single frame of hand tracking."""

    points: list[tuple[int, int]] | None
    handedness: str | None
    confidence: float
    inference_ms: float


class HandTracker:
    """Wraps MediaPipe Tasks HandLandmarker in VIDEO mode."""

    def __init__(
        self,
        model_path: Path = config.MODEL_PATH,
        expected_sha256: str | None = config.EXPECTED_MODEL_SHA256,
        min_detection_conf: float = config.MIN_HAND_DETECTION_CONFIDENCE,
        min_presence_conf: float = config.MIN_HAND_PRESENCE_CONFIDENCE,
        min_tracking_conf: float = config.MIN_TRACKING_CONFIDENCE,
        min_handedness_conf: float = config.MIN_HANDEDNESS_CONFIDENCE,
    ) -> None:
        security.verify_model_integrity(model_path, expected_sha256)
        self.min_handedness_conf = min_handedness_conf
        self._last_timestamp_ms = -1

        options = mp.tasks.vision.HandLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(model_path)),
            running_mode=mp.tasks.vision.RunningMode.VIDEO,
            num_hands=1,
            min_hand_detection_confidence=min_detection_conf,
            min_hand_presence_confidence=min_presence_conf,
            min_tracking_confidence=min_tracking_conf,
        )
        self._detector = mp.tasks.vision.HandLandmarker.create_from_options(options)

    def detect(self, bgr_frame: np.ndarray) -> HandDetectionResult:
        """Run hand landmark detection on a BGR frame and measure inference latency."""
        h, w, _ = bgr_frame.shape
        rgb_frame = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

        timestamp_ms = time.monotonic_ns() // 1_000_000
        if timestamp_ms <= self._last_timestamp_ms:
            timestamp_ms = self._last_timestamp_ms + 1
        self._last_timestamp_ms = timestamp_ms

        t0 = time.perf_counter()
        result = self._detector.detect_for_video(mp_image, timestamp_ms)
        inference_ms = (time.perf_counter() - t0) * 1000.0

        if not result.hand_landmarks:
            return HandDetectionResult(None, None, 0.0, inference_ms)

        handedness_label: str | None = None
        confidence = 1.0
        if result.handedness and result.handedness[0]:
            category = result.handedness[0][0]
            handedness_label = category.category_name
            confidence = float(category.score)

        if confidence < self.min_handedness_conf:
            return HandDetectionResult(None, handedness_label, confidence, inference_ms)

        points = [
            (int(lm.x * w), int(lm.y * h))
            for lm in result.hand_landmarks[0]
        ]
        return HandDetectionResult(points, handedness_label, confidence, inference_ms)

    @staticmethod
    def draw_skeleton(frame: np.ndarray, points: list[tuple[int, int]]) -> None:
        """Draw blue hand connections and bright green landmark dots onto frame."""
        for start, end in HAND_CONNECTIONS:
            cv2.line(frame, points[start], points[end], (255, 0, 0), 2)
        for pt in points:
            cv2.circle(frame, pt, 5, (0, 255, 0), -1)

    def close(self) -> None:
        self._detector.close()

    def __enter__(self) -> HandTracker:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
