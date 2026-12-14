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
