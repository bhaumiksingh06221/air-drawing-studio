"""Interactive hoverable toolbar and HUD overlay for Air Drawing Studio."""

from __future__ import annotations

from dataclasses import dataclass
import time

import cv2
import numpy as np

from canvas import ToolMode
import config
from telemetry import TelemetryTracker


@dataclass(frozen=True)
class ToolbarButton:
    """Represents a hoverable button region in the top toolbar."""

    kind: str       # "color", "tool", or "action"
    value: str      # color index str, ToolMode value, or action name
    label: str
    rect: tuple[int, int, int, int]  # (x1, y1, x2, y2)
    fill_bgr: tuple[int, int, int]
    hold_sec: float = 0.45


class Toolbar:
    """Top toolbar with hover-dwell activation and hold-to-clear safety."""

    HEIGHT = 64

    def __init__(self, frame_width: int) -> None:
        self.frame_width = frame_width
        self.buttons: list[ToolbarButton] = []
        self._build_layout(frame_width)

        self._hovered_id: str | None = None
        self._hover_start_ts: float | None = None
        self._triggered_current_hover = False

    def _build_layout(self, width: int) -> None:
        self.buttons.clear()
        y1, y2 = 10, 54
        x = 14

        # Color swatches
        for idx, (name, bgr) in enumerate(config.PALETTE_COLORS):
            self.buttons.append(
                ToolbarButton("color", str(idx), name[:1], (x, y1, x + 36, y2), bgr)
            )
            x += 44

        x += 12
        # Tool buttons
        tools = [
            (ToolMode.FREEHAND, "PEN"),
            (ToolMode.LINE, "LINE"),
            (ToolMode.RECTANGLE, "RECT"),
            (ToolMode.CIRCLE, "CIRC"),
            (ToolMode.ERASER, "ERASE"),
        ]
        for tool, label in tools:
            w_btn = 58
            if x + w_btn < width - 210:
                self.buttons.append(
                    ToolbarButton("tool", tool.value, label, (x, y1, x + w_btn, y2), (65, 65, 65))
                )
                x += w_btn + 8

        # Right-aligned action buttons
        actions = [
            ("UNDO", "UNDO", (70, 70, 70), 0.45),
            ("REDO", "REDO", (70, 70, 70), 0.45),
            ("CLEAR", "CLR", (40, 40, 140), config.CLEAR_HOLD_SEC),
        ]
        rx = width - 14
        for value, label, fill, hold in reversed(actions):
            w_btn = 58
            self.buttons.append(
                ToolbarButton("action", value, label, (rx - w_btn, y1, rx, y2), fill, hold)
            )
            rx -= w_btn + 8

    def ensure_width(self, width: int) -> None:
        if width != self.frame_width:
            self.frame_width = width
            self._build_layout(width)

    def hit_test(self, point: tuple[int, int] | None) -> ToolbarButton | None:
        if point is None:
