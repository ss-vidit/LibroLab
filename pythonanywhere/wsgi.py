"""WSGI entry point for LibroLab on PythonAnywhere (Beginner/free account).

Serves the landing page, the PWA, and the existing API from one free web app.
"""
import io
import mimetypes
import os
from email.message import Message
from http import HTTPStatus
from pathlib import Path

# server.py reads these at import time, so set them first.
HOME = os.path.expanduser("~")
os.environ.setdefault("LIBROLAB_DATA_DIR", os.path.join(HOME, "librolab-data"))
os.environ.setdefault("LIBROLAB_HTTPS_PROXY", "true")
os.environ.setdefault("LIBROLAB_TRUST_PROXY", "true")

import server  # noqa: E402

BASE_DIR = Path(__file__).resolve().parent
WEB_DIR = BASE_DIR / "web"
APP_DIR = BASE_DIR / "app"

service = server.LibroLabService()

MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".webmanifest": "application/manifest+json",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".ico": "image/x-icon",
    ".txt": "text/plain; charset=utf-8",
    ".xml": "application/xml; charset=utf-8",
    ".apk": "application/vnd.android.package-archive",
}


class WSGIHandler(server.LibroLabHandler):
    """Adapt a WSGI environ into the attributes BaseHTTPRequestHandler used."""

    def __init__(self, environ):
        # Deliberately skip BaseHTTPRequestHandler.__init__ (no socket here).
        self.service = service
        self.command = environ.get("REQUEST_METHOD", "GET").upper()
        query = environ.get("QUERY_STRING", "")
        self.path = environ.get("PATH_INFO", "/") or "/"
        if query:
            self.path += "?" + query
        self.client_address = (environ.get("REMOTE_ADDR", "127.0.0.1"), 0)
        self.request_version = "HTTP/1.1"

        self.headers = Message()
        for key, value in environ.items():
            if key.startswith("HTTP_"):
                name = key[5:].replace("_", "-").title()
                self.headers.add_header(name, value)
        if environ.get("CONTENT_LENGTH"):
            self.headers.add_header("Content-Length", environ["CONTENT_LENGTH"])
        if environ.get("CONTENT_TYPE"):
            self.headers.add_header("Content-Type", environ["CONTENT_TYPE"])

        length = int(environ.get("CONTENT_LENGTH") or 0)
        self.rfile = io.BytesIO(environ.get("wsgi.input").read(length) if length else b"")
        self.wfile = io.BytesIO()
        self._status = 200
        self._response_headers = []

    def send_response(self, status, *args):
        self._status = status

    def send_header(self, key, value):
        self._response_headers.append((str(key), str(value)))

    def end_headers(self):
        pass


def _respond(start_response, status, body, content_type, extra_headers=None):
    headers = [("Content-Type", content_type), ("Content-Length", str(len(body)))]
    if extra_headers:
        headers.extend(extra_headers)
    start_response(status, headers)
    return [body]


def _serve_file(root: Path, relative: str, start_response, extra_headers=None):
    try:
        target = (root / relative).resolve()
        if not target.is_relative_to(root.resolve()) or not target.is_file():
            return _respond(start_response, "404 Not Found", b"Not found", "text/plain; charset=utf-8")
    except (OSError, ValueError):
        return _respond(start_response, "404 Not Found", b"Not found", "text/plain; charset=utf-8")

    content_type = MIME_TYPES.get(target.suffix.lower()) or mimetypes.guess_type(str(target))[0] or "application/octet-stream"
    if "charset=" not in content_type and content_type.startswith("text/"):
        content_type += "; charset=utf-8"
    cache = "no-cache" if target.name in {"index.html", "landing.html", "terms.html", "sw.js", "api-config.js"} else "public, max-age=3600"
    headers = [("Cache-Control", cache), ("X-Content-Type-Options", "nosniff")]
    if extra_headers:
        headers.extend(extra_headers)
    return _respond(start_response, "200 OK", target.read_bytes(), content_type, headers)


def serve_static(path: str, start_response):
    if path in {"/", "/index.html"}:
        return _serve_file(WEB_DIR, "landing.html", start_response)
    if path == "/terms":
        return _serve_file(WEB_DIR, "terms.html", start_response)
    if path in {"/robots.txt", "/sitemap.xml", "/google049f850ea8f7aa73.html"}:
        return _serve_file(WEB_DIR, path.lstrip("/"), start_response)
    if path == "/downloads/LibroLab-v1.1.apk":
        return _serve_file(
            BASE_DIR / "downloads", "LibroLab-v1.1.apk", start_response,
            [("Content-Disposition", 'attachment; filename="LibroLab-v1.1.apk"')],
        )
    if path.startswith("/downloads/"):
        return _respond(start_response, "404 Not Found", b"Not found", "text/plain; charset=utf-8")
    if path.startswith("/static/"):
        return _serve_file(WEB_DIR / "static", path[len("/static/"):], start_response)
    if path in {"/app", "/app/"}:
        return _serve_file(APP_DIR, "index.html", start_response)
    if path.startswith("/app/"):
        relative = path[len("/app/"):] or "index.html"
        return _serve_file(APP_DIR, relative, start_response)
    return None


def application(environ, start_response):
    path = environ.get("PATH_INFO", "/") or "/"
    static_response = serve_static(path, start_response)
    if static_response is not None:
        return static_response

    handler = WSGIHandler(environ)
    handler._handle()
    body = handler.wfile.getvalue()
    try:
        reason = HTTPStatus(handler._status).phrase
    except ValueError:
        reason = "OK"
    start_response(
        f"{handler._status} {reason}",
        [(key, value) for key, value in handler._response_headers if key.lower() != "content-length"] +
        [("Content-Length", str(len(body)))],
    )
    return [body]
