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
                    break

                frame = cv2.flip(frame, 1)
                h, w, _ = frame.shape
                if canvas is None:
                    canvas = Canvas(w, h)

                detection = tracker.detect(frame)
                state = engine.update(
                    detection.points,
                    has_hand_detection=detection.points is not None or detection.confidence > 0,
                )

                if state.color_change_triggered:
                    color_idx = (color_idx + 1) % len(config.PALETTE_COLORS)

                color_name, color_bgr = config.PALETTE_COLORS[color_idx]

                # Hover-dwell toolbar interaction
                hover_pt = state.smoothed_point or state.raw_point
                hovered_btn, hover_progress, btn_triggered = toolbar.update_hover(hover_pt)
                if btn_triggered and hovered_btn is not None:
                    if hovered_btn.kind == "color":
                        color_idx = int(hovered_btn.value)
                        color_name, color_bgr = config.PALETTE_COLORS[color_idx]
                        set_toast(f"Color: {color_name}")
                    elif hovered_btn.kind == "tool":
                        finalize_active_draw()
                        active_tool = ToolMode(hovered_btn.value)
                        set_toast(f"Tool: {active_tool.value}")
                    elif hovered_btn.kind == "action":
                        finalize_active_draw()
                        if hovered_btn.value == "UNDO" and canvas.undo():
                            set_toast("Undo")
                        elif hovered_btn.value == "REDO" and canvas.redo():
                            set_toast("Redo")
                        elif hovered_btn.value == "CLEAR":
                            canvas.clear()
                            set_toast("Canvas cleared")

                in_toolbar = hovered_btn is not None

                # Canvas drawing / erasing / shape preview
                if state.confirmed and state.smoothed_point is not None and not in_toolbar:
                    pt = state.smoothed_point
                    if state.stable_gesture == Gesture.ERASE or (
                        state.stable_gesture == Gesture.DRAW and active_tool == ToolMode.ERASER
                    ):
                        if not stroke_active:
                            canvas.push_undo_snapshot()
                            stroke_active = True
                        canvas.erase_segment(previous_point, pt, config.ERASER_RADIUS)
                        previous_point = pt
                        shape_start = None
                        shape_end = None
                    elif state.stable_gesture == Gesture.DRAW:
                        if active_tool == ToolMode.FREEHAND:
                            if not stroke_active:
                                canvas.push_undo_snapshot()
                                stroke_active = True
                            canvas.draw_freehand(previous_point, pt, color_bgr, brush_radius)
                            previous_point = pt
                        else:
                            if shape_start is None:
                                shape_start = pt
                            shape_end = pt
                    else:
                        finalize_active_draw()
                else:
                    finalize_active_draw()

                output = canvas.composite(frame)
                clean_composite = output.copy()

                if shape_start is not None and shape_end is not None:
                    Canvas.render_shape(
                        output, active_tool, shape_start, shape_end, color_bgr, brush_radius
                    )

                if show_skeleton and detection.points is not None:
                    HandTracker.draw_skeleton(output, detection.points)

                if state.smoothed_point is not None:
                    is_erasing = (
                        state.stable_gesture == Gesture.ERASE
                        or active_tool == ToolMode.ERASER
                    )
                    cursor_color = (0, 0, 255) if is_erasing else color_bgr
                    cursor_r = config.ERASER_RADIUS if is_erasing else brush_radius + 3
                    cv2.circle(output, state.smoothed_point, cursor_r, cursor_color, 2)

                toolbar.draw(output, color_idx, active_tool, hovered_btn, hover_progress)

                active_toast = toast_msg if time.monotonic() < toast_until else None
                gesture_label = (
                    state.stable_gesture.value if state.confirmed else "CHECKING..."
                )
                draw_status_and_hud(
                    output,
                    telemetry,
                    gesture_label,
                    active_tool,
                    brush_radius,
                    canvas_only_export,
                    exporter.is_recording,
                    exporter.recording_elapsed,
                    show_metrics,
                    active_toast,
                )

                if exporter.is_recording:
                    if not exporter.write_frame(output):
                        set_toast("Recording stopped (max duration reached)")

                frame_ms = (time.perf_counter() - t_start) * 1000.0
                telemetry.record_frame(
                    frame_ms=frame_ms,
                    inference_ms=detection.inference_ms,
                    hand_detected=detection.points is not None,
                    debounce_rejected=state.debounce_rejected,
                    raw_point=state.raw_point,
                    smoothed_point=state.smoothed_point,
                )

                cv2.imshow(config.WINDOW_TITLE, output)

            key = cv2.waitKey(1) & 0xFF
            if cv2.getWindowProperty(config.WINDOW_TITLE, cv2.WND_PROP_VISIBLE) < 1:
                break

            if key in (ord("1"), ord("2"), ord("3"), ord("4"), ord("5")):
                idx = key - ord("1")
                if idx < len(config.PALETTE_COLORS):
                    color_idx = idx
                    finalize_active_draw()
                    engine.reset_pointer()
                    set_toast(f"Color: {config.PALETTE_COLORS[color_idx][0]}")
            elif key in (ord("+"), ord("=")):
                brush_radius = min(30, brush_radius + 2)
                set_toast(f"Brush size: {brush_radius}px")
            elif key in (ord("-"), ord("_")):
                brush_radius = max(2, brush_radius - 2)
                set_toast(f"Brush size: {brush_radius}px")
            elif key == ord("z") and canvas is not None:
                finalize_active_draw()
                if canvas.undo():
                    set_toast("Undo")
            elif key == ord("y") and canvas is not None:
                finalize_active_draw()
                if canvas.redo():
                    set_toast("Redo")
            elif key == ord("e"):
                canvas_only_export = not canvas_only_export
                mode_str = "Canvas-Only" if canvas_only_export else "Composite"
                set_toast(f"Export mode: {mode_str}")
            elif key == ord("s") and canvas is not None and not camera_muted:
                try:
                    saved = exporter.save_png(
                        canvas,
                        composite_frame=clean_composite,
                        canvas_only=canvas_only_export,
                    )
                    set_toast(f"Saved {saved.name}")
                    print(f"Saved PNG: {saved}")
                except Exception as exc:
                    set_toast(f"Save failed: {exc}")
            elif key == ord("r") and canvas is not None and not camera_muted:
                if not exporter.is_recording:
                    try:
                        rec_path = exporter.start_recording(canvas.width, canvas.height)
                        set_toast(f"Recording: {rec_path.name}")
                        print(f"Recording started: {rec_path}")
                    except Exception as exc:
                        set_toast(f"Record failed: {exc}")
                else:
                    saved_rec = exporter.stop_recording()
                    if saved_rec:
                        set_toast(f"Saved {saved_rec.name}")
                        print(f"Recording saved: {saved_rec}")
            elif key == ord("d"):
                show_metrics = not show_metrics
            elif key == ord("k"):
                show_skeleton = not show_skeleton
            elif key == ord("m"):
                camera_muted = not camera_muted
                finalize_active_draw()
                engine.reset_pointer()
                if camera_muted:
                    cap.release()
                    set_toast("Camera muted (hardware released)")
                else:
                    cap = cv2.VideoCapture(config.CAMERA_INDEX)
                    if cap.isOpened():
                        cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.FRAME_WIDTH)
                        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.FRAME_HEIGHT)
                        set_toast("Camera resumed")
                    else:
                        camera_muted = True
                        set_toast("Could not reopen camera")
            elif key == ord("b"):
                out_path = telemetry.export_json()
                set_toast(f"Metrics: {out_path.name}")
                print(f"Telemetry exported to {out_path}")
            elif key == ord("c") and canvas is not None:
                finalize_active_draw()
                canvas.clear()
                engine.reset_pointer()
                set_toast("Canvas cleared (Z to undo)")
            elif key == ord("q"):
                break
    finally:
        saved_rec = exporter.stop_recording()
        if saved_rec:
            print(f"Recording finalized: {saved_rec}")
        cap.release()
        cv2.destroyAllWindows()
        tracker.close()


if __name__ == "__main__":
    main()
