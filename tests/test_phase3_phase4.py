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
        canvas = Canvas(200, 150)
        canvas.commit_shape(ToolMode.RECTANGLE, (20, 20), (80, 80), (0, 255, 0), 3)
        self.assertTrue(np.any(canvas.layer[20:81, 20:81]))

        bgra = canvas.to_transparent_png()
        self.assertEqual(bgra.shape, (150, 200, 4))
        self.assertEqual(bgra[0, 0, 3], 0)
        self.assertEqual(bgra[20, 20, 3], 255)

        canvas.erase_segment((20, 20), (80, 80), 40)
        self.assertFalse(np.any(canvas.layer[30:70, 30:70]))


class TestExporter(unittest.TestCase):
    def test_save_png_canvas_only_and_composite(self) -> None:
        canvas = Canvas(160, 120)
        canvas.draw_freehand((10, 10), (40, 40), (255, 0, 0), 4)
        frame = np.full((120, 160, 3), 50, dtype=np.uint8)

        with tempfile.TemporaryDirectory() as tmp:
            exporter = ExportManager(exports_dir=Path(tmp), min_free_disk_mb=1)
            p1 = exporter.save_png(canvas, composite_frame=frame, canvas_only=True)
            img1 = cv2.imread(str(p1), cv2.IMREAD_UNCHANGED)
            self.assertEqual(img1.shape, (120, 160, 4))

            p2 = exporter.save_png(canvas, composite_frame=frame, canvas_only=False)
            img2 = cv2.imread(str(p2), cv2.IMREAD_UNCHANGED)
            self.assertEqual(img2.shape, (120, 160, 3))

    def test_recording_and_duration_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            exporter = ExportManager(
                exports_dir=Path(tmp), max_recording_seconds=0, min_free_disk_mb=1
            )
            rec_path = exporter.start_recording(160, 120, fps=20.0)
            self.assertTrue(exporter.is_recording)
            time.sleep(0.02)
            # Exceeds max_recording_seconds=0 -> auto-stops cleanly
            wrote = exporter.write_frame(np.zeros((120, 160, 3), dtype=np.uint8))
            self.assertFalse(wrote)
            self.assertFalse(exporter.is_recording)
