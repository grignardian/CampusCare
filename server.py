"""Serve the CampusCare browser dashboard and adapt its requests to the service."""

from __future__ import annotations

import json
import mimetypes
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from backend.helpdesk_service import HelpdeskService


ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"


class CampusCareHandler(BaseHTTPRequestHandler):
    server_version = "CampusCare/1.0"

    def log_message(self, format: str, *args: object) -> None:
        print(f"{self.address_string()} - {format % args}")

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, value: str, status: int = 200) -> None:
        self._send(status, value.encode("utf-8"), "application/json; charset=utf-8")

    def _body(self) -> dict[str, str]:
        length = min(int(self.headers.get("Content-Length", "0")), 20_000)
        raw = self.rfile.read(length)
        try:
            value = json.loads(raw or b"{}")
            return {str(key): str(item) for key, item in value.items()}
        except (json.JSONDecodeError, AttributeError, TypeError):
            raise ValueError("Request body must be a JSON object.") from None

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/summary":
            self._json(HelpdeskService.get_dashboard_summary())
        elif parsed.path == "/api/tickets":
            params = parse_qs(parsed.query)
            self._json(HelpdeskService.list_tickets(
                params.get("status", [""])[0], params.get("q", [""])[0]
            ))
        elif parsed.path == "/api/ticket":
            ticket_id = parse_qs(parsed.query).get("id", [""])[0]
            self._json(HelpdeskService.get_ticket(ticket_id))
        elif parsed.path == "/api/articles":
            query = parse_qs(parsed.query).get("q", [""])[0]
            self._json(HelpdeskService.search_help_articles(query))
        else:
            self._serve_static(parsed.path)

    def do_POST(self) -> None:
        try:
            data = self._body()
            if self.path == "/api/tickets":
                result = HelpdeskService.create_ticket(
                    data.get("student_name", ""), data.get("student_email", ""),
                    data.get("category", ""), data.get("subject", ""),
                    data.get("description", ""),
                )
            elif self.path == "/api/reply":
                result = HelpdeskService.add_reply(
                    data.get("ticket_id", ""), data.get("author", "Student"),
                    data.get("message", ""),
                )
            elif self.path == "/api/status":
                result = HelpdeskService.update_ticket_status(
                    data.get("ticket_id", ""), data.get("status", ""),
                )
            else:
                self._json(json.dumps({"ok": False, "error": "Route not found."}), 404)
                return
            self._json(result)
        except ValueError as error:
            self._json(json.dumps({"ok": False, "error": str(error)}), 400)
        except (BrokenPipeError, ConnectionResetError):
            return

    def _serve_static(self, url_path: str) -> None:
        relative = "index.html" if url_path in ("", "/") else url_path.lstrip("/")
        candidate = (WEB / relative).resolve()
        if WEB.resolve() not in candidate.parents and candidate != WEB / "index.html":
            self._send(403, b"Forbidden", "text/plain; charset=utf-8")
            return
        if not candidate.is_file():
            self._send(404, b"Not found", "text/plain; charset=utf-8")
            return
        content_type = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
        if content_type.startswith("text/") or content_type in ("application/javascript",):
            content_type += "; charset=utf-8"
        self._send(200, candidate.read_bytes(), content_type)


if __name__ == "__main__":
    address = os.environ.get("CAMPUSCARE_HOST", "127.0.0.1")
    port = int(os.environ.get("CAMPUSCARE_PORT", "8000"))
    print(f"CampusCare is running at http://{address}:{port}")
    print("Press Ctrl+C to stop.")
    ThreadingHTTPServer((address, port), CampusCareHandler).serve_forever()
