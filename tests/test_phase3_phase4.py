"""Unit tests for Phase 3 (canvas/exporter) and Phase 4 (toolbar UI)."""

from __future__ import annotations

from pathlib import Path
import tempfile
import time
import unittest

import cv2
import numpy as np

from canvas import Canvas, ToolMode
from exporter import ExportManager
from ui_overlay import Toolbar


class TestCanvas(unittest.TestCase):
    def test_draw_undo_redo_and_clear(self) -> None:
        canvas = Canvas(200, 150)
        self.assertFalse(canvas.can_undo())

        canvas.push_undo_snapshot()
        canvas.draw_freehand((10, 10), (50, 50), (0, 0, 255), 4)
        self.assertTrue(np.any(canvas.layer))
        self.assertTrue(canvas.can_undo())

        self.assertTrue(canvas.undo())
        self.assertFalse(np.any(canvas.layer))
        self.assertTrue(canvas.can_redo())

        self.assertTrue(canvas.redo())
        self.assertTrue(np.any(canvas.layer))

        canvas.clear()
        self.assertFalse(np.any(canvas.layer))
        # Clearing is also undoable
        self.assertTrue(canvas.undo())
        self.assertTrue(np.any(canvas.layer))

    def test_shapes_eraser_and_transparent_png(self) -> None:
