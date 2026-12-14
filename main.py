"""Main application loop for Air Drawing Studio (Phases 1-4)."""

from __future__ import annotations

import time

import cv2
import numpy as np

from canvas import Canvas, ToolMode
import config
from exporter import ExportManager
from gesture_engine import Gesture, GestureEngine
from hand_tracker import HandTracker
from telemetry import TelemetryTracker
from ui_overlay import Toolbar, draw_status_and_hud


def main() -> None:
    try:
        tracker = HandTracker()
    except Exception as exc:
        print(f"Startup failed: {exc}")
        return

    cap = cv2.VideoCapture(config.CAMERA_INDEX)
    if not cap.isOpened():
        print("Error: Could not open webcam.")
        tracker.close()
        return

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.FRAME_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.FRAME_HEIGHT)

    engine = GestureEngine()
    telemetry = TelemetryTracker()
    exporter = ExportManager()
    toolbar = Toolbar(config.FRAME_WIDTH)
    canvas: Canvas | None = None

    color_idx = 0
    active_tool = ToolMode.FREEHAND
    brush_radius = config.DEFAULT_BRUSH_RADIUS
    canvas_only_export = config.DEFAULT_EXPORT_CANVAS_ONLY

    show_metrics = True
    show_skeleton = True
    camera_muted = False

    previous_point: tuple[int, int] | None = None
    stroke_active = False
    shape_start: tuple[int, int] | None = None
    shape_end: tuple[int, int] | None = None

    toast_msg: str | None = None
    toast_until = 0.0

    def set_toast(msg: str, duration: float = 2.5) -> None:
        nonlocal toast_msg, toast_until
        toast_msg = msg
        toast_until = time.monotonic() + duration

    def finalize_active_draw() -> None:
        nonlocal previous_point, stroke_active, shape_start, shape_end
        if shape_start is not None and shape_end is not None and canvas is not None:
            _, c_bgr = config.PALETTE_COLORS[color_idx]
            canvas.commit_shape(active_tool, shape_start, shape_end, c_bgr, brush_radius)
        previous_point = None
        stroke_active = False
        shape_start = None
        shape_end = None

    try:
        while True:
            t_start = time.perf_counter()

            if camera_muted:
                h = canvas.height if canvas is not None else config.FRAME_HEIGHT
                w = canvas.width if canvas is not None else config.FRAME_WIDTH
                display = np.zeros((h, w, 3), dtype=np.uint8)
                cv2.putText(
                    display,
                    "CAMERA MUTED (Press M to resume)",
                    (w // 2 - 220, h // 2),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (0, 200, 255),
                    2,
                )
                cv2.imshow(config.WINDOW_TITLE, display)
            else:
                ok, frame = cap.read()
                if not ok:
                    print("Error: Could not read camera frame.")
