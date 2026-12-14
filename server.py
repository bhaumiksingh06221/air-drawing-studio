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
                model_ok = False

            latest_bench = None
            if config.BENCHMARKS_DIR.is_dir():
                files = sorted(config.BENCHMARKS_DIR.glob("telemetry_*.json"))
                if files:
                    latest_bench = json.loads(files[-1].read_text(encoding="utf-8"))

            self._send_json(200, {"model_verified": model_ok, "latest_benchmark": latest_bench})
            return

        super().do_GET()

    def do_POST(self) -> None:
        if self.path == "/api/save-png":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 15_000_000:
                    self._send_json(400, {"error": "Invalid payload size"})
                    return

                payload = json.loads(self.rfile.read(length).decode("utf-8"))
                data_url: str = payload.get("image", "")
                if not data_url.startswith("data:image/png;base64,"):
                    self._send_json(400, {"error": "Expected PNG data URL"})
                    return

                raw_png = base64.b64decode(data_url.split(",", 1)[1], validate=True)
                security.check_disk_space(config.EXPORTS_DIR, config.MIN_FREE_DISK_MB)
                out_path = security.safe_export_path(config.EXPORTS_DIR, "web_canvas", "png")
                out_path.write_bytes(raw_png)
                self._send_json(200, {"filename": out_path.name, "path": str(out_path)})
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})
            return

        self._send_json(404, {"error": "Not found"})


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), StudioHandler)
    print(f"Air Drawing Studio local server running at http://{HOST}:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
