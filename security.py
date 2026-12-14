"""Security, privacy, and integrity helpers for Air Drawing Studio."""

from __future__ import annotations

import hashlib
import re
import shutil
import urllib.request
from datetime import datetime
from pathlib import Path

import config


class SecurityError(RuntimeError):
    """Raised when a security or integrity check fails."""


def compute_sha256(file_path: Path, chunk_size: int = 65536) -> str:
    """Return the lowercase SHA-256 hex digest of a file."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        while chunk := handle.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def verify_model_integrity(
    model_path: Path = config.MODEL_PATH,
    expected_sha256: str | None = config.EXPECTED_MODEL_SHA256,
) -> str:
    """Verify that the MediaPipe model exists, is non-empty, and matches any pinned hash."""
    if not model_path.is_file():
        raise FileNotFoundError(
            f"MediaPipe model not found at '{model_path}'. "
            "Run `python security.py --download` to fetch it from the official source."
        )

    if model_path.stat().st_size == 0:
        raise SecurityError(f"Model file '{model_path}' is empty or corrupted.")

    actual_hash = compute_sha256(model_path)
    if expected_sha256 is not None:
        normalized = expected_sha256.strip().lower()
        if actual_hash != normalized:
            raise SecurityError(
                f"Model SHA-256 mismatch for '{model_path}': "
