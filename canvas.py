"""Drawing canvas with undo/redo history, localized eraser, and shape tools."""

from __future__ import annotations

from collections import deque
from enum import Enum
import math

import cv2
import numpy as np


class ToolMode(str, Enum):
    FREEHAND = "PEN"
    LINE = "LINE"
    RECTANGLE = "RECT"
    CIRCLE = "CIRC"
    ERASER = "ERASE"


class Canvas:
    """Manages the drawing buffer, undo/redo snapshots, and shape rendering."""

    def __init__(self, width: int, height: int, max_history: int = 25) -> None:
        self.width = width
        self.height = height
        self.layer = np.zeros((height, width, 3), dtype=np.uint8)
        self._undo_stack: deque[np.ndarray] = deque(maxlen=max_history)
        self._redo_stack: deque[np.ndarray] = deque(maxlen=max_history)

    def push_undo_snapshot(self) -> None:
        """Save current canvas state before a destructive or new stroke operation."""
        self._undo_stack.append(self.layer.copy())
        self._redo_stack.clear()

    def can_undo(self) -> bool:
        return len(self._undo_stack) > 0

    def can_redo(self) -> bool:
        return len(self._redo_stack) > 0

    def undo(self) -> bool:
        """Restore the most recent canvas snapshot."""
        if not self._undo_stack:
            return False
        self._redo_stack.append(self.layer.copy())
        self.layer = self._undo_stack.pop()
        return True

    def redo(self) -> bool:
        """Re-apply a previously undone canvas snapshot."""
        if not self._redo_stack:
            return False
        self._undo_stack.append(self.layer.copy())
        self.layer = self._redo_stack.pop()
        return True

    def clear(self) -> None:
        """Clear the canvas while preserving undo history."""
        if np.any(self.layer):
            self.push_undo_snapshot()
            self.layer[:] = 0

    def draw_freehand(
        self,
        pt1: tuple[int, int] | None,
        pt2: tuple[int, int],
        color: tuple[int, int, int],
        radius: int,
    ) -> None:
        """Draw a smooth segment from pt1 to pt2 (or a dot if pt1 is None)."""
        if pt1 is not None:
            cv2.line(self.layer, pt1, pt2, color, radius * 2)
        cv2.circle(self.layer, pt2, radius, color, -1)

    def erase_segment(
        self,
        pt1: tuple[int, int] | None,
        pt2: tuple[int, int],
        radius: int,
    ) -> None:
        """Erase along a segment so fast hand movements do not leave gaps."""
        if pt1 is not None:
            cv2.line(self.layer, pt1, pt2, (0, 0, 0), radius * 2)
        cv2.circle(self.layer, pt2, radius, (0, 0, 0), -1)

    @staticmethod
    def render_shape(
        target: np.ndarray,
        tool: ToolMode,
        start_pt: tuple[int, int],
        end_pt: tuple[int, int],
        color: tuple[int, int, int],
        radius: int,
    ) -> None:
        """Render LINE, RECTANGLE, or CIRCLE onto target image."""
        thickness = max(2, radius * 2)
        if tool == ToolMode.LINE:
            cv2.line(target, start_pt, end_pt, color, thickness)
        elif tool == ToolMode.RECTANGLE:
            cv2.rectangle(target, start_pt, end_pt, color, thickness)
        elif tool == ToolMode.CIRCLE:
            r = int(math.hypot(end_pt[0] - start_pt[0], end_pt[1] - start_pt[1]))
            cv2.circle(target, start_pt, max(1, r), color, thickness)

    def commit_shape(
        self,
        tool: ToolMode,
        start_pt: tuple[int, int],
        end_pt: tuple[int, int],
        color: tuple[int, int, int],
        radius: int,
    ) -> None:
        """Save undo snapshot and commit a geometric shape onto the canvas."""
        self.push_undo_snapshot()
        self.render_shape(self.layer, tool, start_pt, end_pt, color, radius)

    def composite(self, frame: np.ndarray) -> np.ndarray:
        """Overlay non-empty canvas pixels onto a BGR camera frame."""
        output = frame.copy()
        mask = np.any(self.layer > 0, axis=2)
        output[mask] = self.layer[mask]
        return output

    def to_transparent_png(self) -> np.ndarray:
        """Return a 4-channel BGRA image with transparent background."""
        bgra = cv2.cvtColor(self.layer, cv2.COLOR_BGR2BGRA)
        mask = np.any(self.layer > 0, axis=2)
        bgra[:, :, 3] = np.where(mask, 255, 0).astype(np.uint8)
        return bgra
