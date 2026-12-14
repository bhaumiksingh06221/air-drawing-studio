"""Gesture classification, debouncing, cooldowns, and pointer smoothing."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import math
import time

import config


class Gesture(str, Enum):
    NO_HAND = "NO HAND"
    LOW_CONFIDENCE = "LOW CONFIDENCE"
    NONE = "NO GESTURE"
    DRAW = "DRAW"
    CHANGE_COLOR = "CHANGE COLOR"
    ERASE = "ERASE"
    PAUSE = "PAUSE DRAWING"


@dataclass(frozen=True)
class GestureState:
    """Resolved gesture and pointer state for a single frame."""

    raw_gesture: Gesture
    stable_gesture: Gesture
    confirmed: bool
    color_change_triggered: bool
    debounce_rejected: bool
    raw_point: tuple[int, int] | None
    smoothed_point: tuple[int, int] | None


def classify_landmarks(points: list[tuple[int, int]]) -> Gesture:
    """Classify 21 pixel-space hand landmarks into a raw Gesture."""
    if len(points) != 21:
        return Gesture.NONE

    index_up = points[8][1] < points[6][1]
    middle_up = points[12][1] < points[10][1]
    ring_up = points[16][1] < points[14][1]
    pinky_up = points[20][1] < points[18][1]

    thumb_dist = math.hypot(points[4][0] - points[5][0], points[4][1] - points[5][1])
    palm_width = math.hypot(points[5][0] - points[17][0], points[5][1] - points[17][1])
    thumb_up = palm_width > 0 and thumb_dist > 0.4 * palm_width

    if index_up and middle_up and ring_up and pinky_up and thumb_up:
        return Gesture.PAUSE
    if index_up and middle_up and not ring_up and not pinky_up:
        return Gesture.CHANGE_COLOR
