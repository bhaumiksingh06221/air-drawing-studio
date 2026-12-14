"""Localhost HTTP server for Air Drawing Studio web UI and safe export API."""

from __future__ import annotations

import base64
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path

import config
import security

WEB_DIR = config.BASE_DIR / "web"
HOST = "127.0.0.1"
PORT = 8000


class StudioHandler(SimpleHTTPRequestHandler):
    """Serves static web assets and local JSON/PNG endpoints."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, directory=str(WEB_DIR), **kwargs)

    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/models/hand_landmarker.task":
            try:
                security.verify_model_integrity()
                data = config.MODEL_PATH.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except Exception as exc:
                self._send_json(404, {"error": str(exc)})
            return

        if self.path == "/api/status":
            model_ok = False
            try:
                security.verify_model_integrity()
                model_ok = True
            except Exception:
