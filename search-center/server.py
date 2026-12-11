"""Local search server. Runs only on this computer (127.0.0.1), never on the internet.

Start:  python search-center/server.py
Open:   http://127.0.0.1:8765/

Routes:
  /                      the search page
  /api/search?q=...      search results as JSON
  /api/incident/<id>     one item, with its saved article text from the vault
"""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from search_core import search, _connect  # noqa: E402
from synonyms import CONCEPTS  # noqa: E402
from vault import VAULT  # noqa: E402

HOST, PORT = "127.0.0.1", 8765


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, body: bytes, ctype: str):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status, payload):
        self._send(status, json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/":
            with open(os.path.join(HERE, "public", "index.html"), "rb") as fh:
                return self._send(200, fh.read(), "text/html; charset=utf-8")

        if url.path == "/api/options":
            con = _connect()
            countries = [r[0] for r in con.execute(
                "SELECT country, COUNT(*) c FROM incidents WHERE country <> '' GROUP BY country ORDER BY c DESC").fetchall()]
            bounds = con.execute("SELECT MIN(date_iso), MAX(date_iso) FROM incidents WHERE date_iso <> ''").fetchone()
            con.close()
            return self._json(200, {"countries": countries, "topics": list(CONCEPTS.keys()),
                                    "min_date": bounds[0], "max_date": bounds[1]})

        if url.path == "/api/search":
            params = parse_qs(url.query)
            q = params.get("q", [""])[0][:500]
            extra = {
                "country": params.get("country", [""])[0][:60] or None,
                "date_from": params.get("from", [""])[0][:10] or None,
                "date_to": params.get("to", [""])[0][:10] or None,
                "topics": [t for t in params.get("topic", []) if t in CONCEPTS],
            }
            try:
                limit = min(max(int(params.get("limit", ["50"])[0]), 1), 500)
                offset = max(int(params.get("offset", ["0"])[0]), 0)
                return self._json(200, search(q, limit=limit, offset=offset, extra=extra))
            except FileNotFoundError as exc:
                return self._json(500, {"error": str(exc)})

        if url.path.startswith("/api/incident/"):
            rid = url.path.rsplit("/", 1)[-1]
            if not rid.isalnum() or len(rid) != 16:
                return self._json(400, {"error": "bad id"})
            con = _connect()
            row = con.execute("SELECT * FROM incidents WHERE id = ?", (rid,)).fetchone()
            con.close()
            if not row:
                return self._json(404, {"error": "not found"})
            vault_path = os.path.join(VAULT, rid[:2], rid + ".json")
            vault = json.load(open(vault_path, encoding="utf-8")) if os.path.exists(vault_path) else None
            return self._json(200, {"item": dict(row), "vault": vault})

        self._send(404, b"Not found", "text/plain; charset=utf-8")

    def log_message(self, fmt, *args):  # keep the console quiet
        pass


if __name__ == "__main__":
    print(f"Search Center running: http://{HOST}:{PORT}/  (this computer only)")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
