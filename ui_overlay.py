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
            return None
        px, py = point
        for btn in self.buttons:
            x1, y1, x2, y2 = btn.rect
            if x1 <= px <= x2 and y1 <= py <= y2:
                return btn
        return None

    def update_hover(
        self,
        point: tuple[int, int] | None,
        now: float | None = None,
    ) -> tuple[ToolbarButton | None, float, bool]:
        """Update hover-dwell state; returns (hovered_button, progress_0_to_1, triggered)."""
        current_time = time.monotonic() if now is None else now
        btn = self.hit_test(point)

        if btn is None:
            self._hovered_id = None
            self._hover_start_ts = None
            self._triggered_current_hover = False
            return None, 0.0, False

        btn_id = f"{btn.kind}:{btn.value}"
        if btn_id != self._hovered_id:
            self._hovered_id = btn_id
            self._hover_start_ts = current_time
            self._triggered_current_hover = False
            return btn, 0.0, False

        elapsed = current_time - (self._hover_start_ts or current_time)
        progress = min(1.0, elapsed / max(0.05, btn.hold_sec))
        triggered = False
        if progress >= 1.0 and not self._triggered_current_hover:
            self._triggered_current_hover = True
            triggered = True
        return btn, progress, triggered

    def draw(
        self,
        frame: np.ndarray,
        active_color_idx: int,
        active_tool: ToolMode,
        hovered_btn: ToolbarButton | None,
        hover_progress: float,
    ) -> None:
        """Render the top toolbar onto frame."""
        self.ensure_width(frame.shape[1])
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (frame.shape[1], self.HEIGHT), (28, 28, 28), -1)
        cv2.addWeighted(overlay, 0.78, frame, 0.22, 0, frame)

        for btn in self.buttons:
            x1, y1, x2, y2 = btn.rect
            cv2.rectangle(frame, (x1, y1), (x2, y2), btn.fill_bgr, -1)

            is_selected = (
                (btn.kind == "color" and btn.value == str(active_color_idx))
                or (btn.kind == "tool" and btn.value == active_tool.value)
            )
            border_color = (255, 255, 255) if is_selected else (120, 120, 120)
            border_thick = 2 if is_selected else 1
            cv2.rectangle(frame, (x1, y1), (x2, y2), border_color, border_thick)

            if btn.kind != "color":
                cv2.putText(
                    frame,
                    btn.label,
                    (x1 + 8, y1 + 28),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.46,
                    (255, 255, 255),
                    1,
                )

            if hovered_btn is btn and hover_progress > 0:
                bar_w = int((x2 - x1) * hover_progress)
                cv2.rectangle(frame, (x1, y2 - 5), (x1 + bar_w, y2), (0, 255, 255), -1)


def draw_status_and_hud(
    frame: np.ndarray,
    telemetry: TelemetryTracker,
    gesture_text: str,
    active_tool: ToolMode,
    brush_radius: int,
    canvas_only_export: bool,
    is_recording: bool,
    recording_elapsed: float,
    show_metrics: bool,
    toast_message: str | None = None,
) -> None:
    """Render status badges, optional telemetry HUD, and bottom keybind bar."""
    h, w, _ = frame.shape
    y_base = Toolbar.HEIGHT + 26

    cv2.putText(
        frame,
        f"{gesture_text} | {active_tool.value} ({brush_radius}px)",
        (16, y_base),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (0, 255, 0),
        2,
    )

    export_mode = "CANVAS-ONLY" if canvas_only_export else "COMPOSITE"
    cv2.putText(
        frame,
        f"CAMERA LIVE | EXPORT: {export_mode}",
        (w - 340, y_base),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.52,
        (200, 230, 255),
        1,
    )

    if is_recording:
        cv2.circle(frame, (w - 360, y_base - 6), 7, (0, 0, 255), -1)
        cv2.putText(
            frame,
            f"REC {int(recording_elapsed)}s / {config.MAX_RECORDING_SECONDS}s",
            (w - 340, y_base + 24),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.52,
            (0, 0, 255),
            2,
        )

    if show_metrics:
        snap = telemetry.snapshot()
        lines = [
            f"FPS: {snap.fps:.1f} ({snap.avg_frame_ms:.1f} ms)",
            f"MediaPipe: {snap.avg_inference_ms:.1f} ms",
            f"Hand Drop: {snap.hand_drop_rate_pct:.1f}%",
            f"Debounce Rejects: {snap.debounce_rejections}",
            f"Jitter: {snap.avg_jitter_px:.1f} px",
        ]
        for idx, line in enumerate(lines):
            cv2.putText(
                frame,
                line,
                (16, y_base + 28 + idx * 22),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (0, 255, 255),
                1,
            )

    if toast_message:
        cv2.putText(
            frame,
            toast_message,
            (16, h - 54),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (0, 255, 255),
            2,
        )

    cv2.rectangle(frame, (0, h - 38), (w, h), (28, 28, 28), -1)
    cv2.putText(
        frame,
        "1-5:Color | +/-:Size | Z/Y:Undo/Redo | S:Save PNG | E:Export Mode | R:Rec | M:Mute | D:HUD | Q:Quit",
        (12, h - 13),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.43,
        (220, 220, 220),
        1,
    )
