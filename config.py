"""Central configuration for Air Drawing Studio."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
MODELS_DIR = BASE_DIR / "models"
EXPORTS_DIR = BASE_DIR / "exports"
BENCHMARKS_DIR = BASE_DIR / "benchmarks"

MODEL_FILENAME = "hand_landmarker.task"
MODEL_PATH = MODELS_DIR / MODEL_FILENAME
MODEL_DOWNLOAD_URL = (
    "https://storage.googleapis.com/mediapipe-models/"
    "hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task"
)

# Optional pinned SHA-256 checksum for models/hand_landmarker.task.
# Set to a hex digest string once you download and verify your model,
# or run `python security.py --hash` to print and pin it.
EXPECTED_MODEL_SHA256: str | None = (
    "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"
)

# ---------------- CAMERA & WINDOW ----------------
CAMERA_INDEX = 0
FRAME_WIDTH = 1280
FRAME_HEIGHT = 720
WINDOW_TITLE = "Air Drawing Studio (Hardened)"

# ---------------- TRACKING & GESTURE TUNING ----------------
MIN_HAND_DETECTION_CONFIDENCE = 0.5
MIN_HAND_PRESENCE_CONFIDENCE = 0.5
MIN_TRACKING_CONFIDENCE = 0.5
MIN_HANDEDNESS_CONFIDENCE = 0.5

SMOOTHING_ALPHA = 0.55          # EMA smoothing factor (0 < alpha <= 1; higher = less lag)
STABLE_FRAMES = 2               # Consecutive frames required to confirm a gesture
GESTURE_COOLDOWN_SEC = 0.8      # Cooldown between discrete actions (e.g., color switch)
CLEAR_HOLD_SEC = 1.5            # Hold duration required for destructive clear

# ---------------- DRAWING DEFAULTS ----------------
DEFAULT_BRUSH_RADIUS = 6
ERASER_RADIUS = 24
PALETTE_COLORS: list[tuple[str, tuple[int, int, int]]] = [
    ("RED", (0, 0, 255)),
    ("GREEN", (0, 255, 0)),
    ("BLUE", (255, 0, 0)),
    ("YELLOW", (0, 255, 255)),
    ("WHITE", (255, 255, 255)),
]

# ---------------- SECURITY & PRIVACY ----------------
DEFAULT_EXPORT_CANVAS_ONLY = True   # Never export webcam feed unless explicitly toggled
MAX_RECORDING_SECONDS = 300         # 5-minute safety cap on MP4 recordings
MIN_FREE_DISK_MB = 250              # Refuse new recordings if free disk space is low
