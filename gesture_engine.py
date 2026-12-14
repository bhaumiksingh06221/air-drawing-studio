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
    if not index_up and not middle_up and not ring_up and not pinky_up:
        return Gesture.ERASE
    if index_up and not middle_up:
        return Gesture.DRAW
    return Gesture.NONE


class GestureEngine:
    """Debounces raw gestures, enforces cooldowns, and smooths the drawing pointer."""

    def __init__(
        self,
        stable_frames: int = config.STABLE_FRAMES,
        cooldown_sec: float = config.GESTURE_COOLDOWN_SEC,
        smoothing_alpha: float = config.SMOOTHING_ALPHA,
    ) -> None:
        self.stable_frames = max(1, stable_frames)
        self.cooldown_sec = cooldown_sec
        self.smoothing_alpha = smoothing_alpha

        self._candidate: Gesture | None = None
        self._candidate_count = 0
        self._stable_gesture = Gesture.NO_HAND
        self._last_triggered: Gesture | None = None
        self._last_color_change_ts = 0.0
        self._smoothed_point: tuple[int, int] | None = None

    def reset_pointer(self) -> None:
        """Clear pointer smoothing history (e.g., when lifting the finger)."""
        self._smoothed_point = None

    def update(
        self,
        points: list[tuple[int, int]] | None,
        has_hand_detection: bool = True,
        now: float | None = None,
    ) -> GestureState:
        """Process one frame of landmarks and return the stabilized GestureState."""
        current_time = time.monotonic() if now is None else now

        if points is None:
            raw_gesture = Gesture.NO_HAND if not has_hand_detection else Gesture.LOW_CONFIDENCE
            raw_point = None
        else:
            raw_gesture = classify_landmarks(points)
            raw_point = points[8]

        debounce_rejected = False
        if raw_gesture == self._candidate:
            self._candidate_count += 1
        else:
            if self._candidate is not None and 0 < self._candidate_count < self.stable_frames:
                debounce_rejected = True
            self._candidate = raw_gesture
            self._candidate_count = 1

        if self._candidate_count >= self.stable_frames:
            self._stable_gesture = self._candidate

        confirmed = (
            raw_gesture == self._stable_gesture
            and self._candidate_count >= self.stable_frames
        )

        color_change_triggered = False
        if confirmed:
            if (
                self._stable_gesture == Gesture.CHANGE_COLOR
                and self._last_triggered != Gesture.CHANGE_COLOR
                and (current_time - self._last_color_change_ts) >= self.cooldown_sec
            ):
                color_change_triggered = True
                self._last_color_change_ts = current_time
            self._last_triggered = self._stable_gesture

        active_pointer_gesture = confirmed and self._stable_gesture in (
            Gesture.DRAW,
            Gesture.ERASE,
        )
        if active_pointer_gesture and raw_point is not None:
            if self._smoothed_point is None:
                self._smoothed_point = raw_point
            else:
                a = self.smoothing_alpha
                sx = int(a * raw_point[0] + (1.0 - a) * self._smoothed_point[0])
                sy = int(a * raw_point[1] + (1.0 - a) * self._smoothed_point[1])
                self._smoothed_point = (sx, sy)
        else:
            self._smoothed_point = None

        return GestureState(
            raw_gesture=raw_gesture,
            stable_gesture=self._stable_gesture,
            confirmed=confirmed,
            color_change_triggered=color_change_triggered,
            debounce_rejected=debounce_rejected,
            raw_point=raw_point,
            smoothed_point=self._smoothed_point,
        )
