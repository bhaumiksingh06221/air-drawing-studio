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

