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
