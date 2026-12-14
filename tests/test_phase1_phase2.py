"""Unit tests for Phase 1 (security/config) and Phase 2 (gestures/telemetry)."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from gesture_engine import Gesture, GestureEngine, classify_landmarks
import security
from telemetry import TelemetryTracker


def make_hand_points(
    *,
    thumb_up: bool = False,
    index_up: bool = False,
    middle_up: bool = False,
    ring_up: bool = False,
    pinky_up: bool = False,
    index_tip: tuple[int, int] = (200, 100),
) -> list[tuple[int, int]]:
    """Build a synthetic 21-point hand landmark list for deterministic testing."""
    pts = [(200, 300)] * 21
    # Palm width: points[5] to points[17] = 100 px
    pts[5] = (150, 200)
    pts[17] = (250, 200)

    # Thumb: distance from pts[4] to pts[5] > 40 px when extended
    pts[4] = (80, 200) if thumb_up else (155, 205)

    # Index (tip 8, pip 6)
    pts[6] = (150, 180)
    pts[8] = index_tip if index_up else (150, 220)

    # Middle (tip 12, pip 10)
    pts[10] = (180, 180)
    pts[12] = (180, 100) if middle_up else (180, 220)

    # Ring (tip 16, pip 14)
    pts[14] = (210, 180)
    pts[16] = (210, 100) if ring_up else (210, 220)

    # Pinky (tip 20, pip 18)
    pts[18] = (240, 180)
    pts[20] = (240, 100) if pinky_up else (240, 220)

    return pts


class TestSecurity(unittest.TestCase):
    def test_verify_model_integrity_valid_and_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            model = Path(tmp) / "hand_landmarker.task"
            model.write_bytes(b"fake-model-bytes")
            digest = security.verify_model_integrity(model, expected_sha256=None)
            self.assertEqual(len(digest), 64)
            self.assertEqual(security.verify_model_integrity(model, digest), digest)

            with self.assertRaises(security.SecurityError):
                security.verify_model_integrity(model, "0" * 64)

    def test_verify_model_integrity_missing_or_empty(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.task"
            with self.assertRaises(FileNotFoundError):
                security.verify_model_integrity(missing)

            empty = Path(tmp) / "empty.task"
            empty.write_bytes(b"")
            with self.assertRaises(security.SecurityError):
                security.verify_model_integrity(empty)

    def test_download_rejects_http(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(security.SecurityError):
                security.download_model("http://example.com/model.task", Path(tmp) / "m.task")

    def test_safe_export_path_sanitizes_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "exports"
            out = security.safe_export_path(base, "../../evil/name", "PNG")
            self.assertEqual(out.parent, base.resolve())
            self.assertTrue(out.name.endswith(".png"))
            self.assertNotIn("..", out.name)

    def test_check_disk_space(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            free_mb = security.check_disk_space(Path(tmp), min_free_mb=1)
            self.assertGreater(free_mb, 1.0)
            with self.assertRaises(security.SecurityError):
                security.check_disk_space(Path(tmp), min_free_mb=10**12)


class TestGestureEngine(unittest.TestCase):
    def test_classify_landmarks(self) -> None:
        self.assertEqual(classify_landmarks(make_hand_points(index_up=True)), Gesture.DRAW)
        self.assertEqual(
            classify_landmarks(make_hand_points(index_up=True, middle_up=True)),
            Gesture.CHANGE_COLOR,
        )
        self.assertEqual(classify_landmarks(make_hand_points()), Gesture.ERASE)
        self.assertEqual(
            classify_landmarks(
                make_hand_points(
                    thumb_up=True,
                    index_up=True,
                    middle_up=True,
                    ring_up=True,
                    pinky_up=True,
                )
            ),
            Gesture.PAUSE,
        )

    def test_debouncing_and_smoothing(self) -> None:
        engine = GestureEngine(stable_frames=3, cooldown_sec=1.0, smoothing_alpha=0.5)
        draw_pts_1 = make_hand_points(index_up=True, index_tip=(100, 100))
        draw_pts_2 = make_hand_points(index_up=True, index_tip=(200, 100))

        # Frame 1 & 2: not yet confirmed
        s1 = engine.update(draw_pts_1, now=1.0)
        self.assertFalse(s1.confirmed)
        s2 = engine.update(draw_pts_1, now=1.1)
        self.assertFalse(s2.confirmed)

        # Frame 3: confirmed DRAW
        s3 = engine.update(draw_pts_1, now=1.2)
        self.assertTrue(s3.confirmed)
        self.assertEqual(s3.stable_gesture, Gesture.DRAW)
        self.assertEqual(s3.smoothed_point, (100, 100))

        # Frame 4: EMA smoothing moves halfway from (100,100) to (200,100)
        s4 = engine.update(draw_pts_2, now=1.3)
        self.assertEqual(s4.smoothed_point, (150, 100))

        # Single-frame flicker to ERASE triggers debounce_rejected when reverting
        erase_pts = make_hand_points()
        s5 = engine.update(erase_pts, now=1.4)
        self.assertFalse(s5.confirmed)
        s6 = engine.update(draw_pts_2, now=1.5)
        self.assertTrue(s6.debounce_rejected)

    def test_color_change_cooldown(self) -> None:
        engine = GestureEngine(stable_frames=2, cooldown_sec=5.0)
        peace = make_hand_points(index_up=True, middle_up=True)
        pause = make_hand_points(
            thumb_up=True, index_up=True, middle_up=True, ring_up=True, pinky_up=True
        )

        engine.update(peace, now=10.0)
        s2 = engine.update(peace, now=10.1)
        self.assertTrue(s2.color_change_triggered)

        # Switch away and back within cooldown -> should NOT trigger again
        engine.update(pause, now=10.2)
        engine.update(pause, now=10.3)
        engine.update(peace, now=11.0)
        s6 = engine.update(peace, now=11.1)
        self.assertFalse(s6.color_change_triggered)


class TestTelemetry(unittest.TestCase):
    def test_snapshot_and_exports(self) -> None:
        tracker = TelemetryTracker(window_size=10)
        tracker.record_frame(20.0, 8.0, True, False, (100, 100), (97, 96))
        tracker.record_frame(20.0, 12.0, False, True, None, None)

        snap = tracker.snapshot()
        self.assertEqual(snap.total_frames, 2)
        self.assertAlmostEqual(snap.fps, 50.0)
        self.assertAlmostEqual(snap.avg_inference_ms, 10.0)
        self.assertAlmostEqual(snap.hand_drop_rate_pct, 50.0)
        self.assertEqual(snap.debounce_rejections, 1)
        self.assertAlmostEqual(snap.avg_jitter_px, 5.0)

        with tempfile.TemporaryDirectory() as tmp:
            json_path = tracker.export_json(Path(tmp))
            csv_path = tracker.export_csv(Path(tmp))
            data = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(data["total_frames"], 2)
            self.assertTrue(csv_path.is_file())


if __name__ == "__main__":
    unittest.main()
