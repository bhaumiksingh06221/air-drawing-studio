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
                f"expected {normalized}, got {actual_hash}."
            )
    return actual_hash


def download_model(
    url: str = config.MODEL_DOWNLOAD_URL,
    dest_path: Path = config.MODEL_PATH,
    expected_sha256: str | None = config.EXPECTED_MODEL_SHA256,
) -> str:
    """Download the MediaPipe model over HTTPS and verify its integrity."""
    if not url.startswith("https://"):
        raise SecurityError(f"Refusing insecure model download URL: {url}")

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest_path.with_suffix(".task.tmp")

    try:
        with urllib.request.urlopen(url, timeout=30) as response, tmp_path.open("wb") as out:
            shutil.copyfileobj(response, out)

        actual_hash = compute_sha256(tmp_path)
        if expected_sha256 is not None and actual_hash != expected_sha256.strip().lower():
            raise SecurityError(
                f"Downloaded model failed SHA-256 verification "
                f"(expected {expected_sha256}, got {actual_hash})."
            )

        tmp_path.replace(dest_path)
        return actual_hash
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)


def safe_export_path(
    base_dir: Path,
    prefix: str,
    ext: str,
    timestamp: datetime | None = None,
) -> Path:
