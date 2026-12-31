"""Run Cyber Watch on your own computer.

    python run.py              collect news, update predictions, then open the site
    python run.py --collect    only collect news and update predictions
    python run.py --serve      only open the site (no collection)
    python run.py --test       run the rule tests
    python run.py --port 8080  use another port (default 8000)

Needs only Python 3.10 or newer; no packages to install. Works the same on Windows, macOS and Linux.
The site is served on http://127.0.0.1:<port>, so only this computer can open it.
"""

import argparse
import functools
import http.server
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path

import site_files

ROOT = Path(__file__).resolve().parent


STEP_MINUTES = 25   # no step takes this long; one that hangs is stopped, so the next round can start


def step(name, script):
    print(f"\n== {name}")
    try:
        code = subprocess.call([sys.executable, str(ROOT / script)], cwd=ROOT, timeout=STEP_MINUTES * 60)
    except subprocess.TimeoutExpired:
        print(f"{name} was stopped after {STEP_MINUTES} minutes")
        return False
    if code:
        print(f"{name} stopped with code {code}")
    return code == 0


def collect():
    ok = step("Collecting news", "scripts/collect.py")
    step("Updating predictions", "scripts/predict.py")
    step("Updating the search index", "scripts/build_search_index.py")
    return ok


class Handler(http.server.SimpleHTTPRequestHandler):
    def parse_request(self):
        """Every request passes here first: one that came by another name than this computer's own is refused."""
        if not super().parse_request():
            return False
        if site_files.own_address(self.headers.get("Host")):
            return True
        self.send_error(403, "Open this site as 127.0.0.1")
        return False

    def do_GET(self):
        if self.path.split("?", 1)[0] == "/forecast":  # the Risk Forecast page is part of the PC version only
            body = b"<!doctype html><meta charset='utf-8'><body style='background:#1f3354;color:#fff;font-family:sans-serif'><p>Risk Forecast is coming soon.</p>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def send_head(self):
        """Only the files listed in site_files.py are sent; a tab address (/analysis, /weekly, ...) gets the site itself."""
        if site_files.public_file(self.path) is None:
            if not site_files.is_page_address(self.path):
                self.send_error(404, "Not found")
                return None
            self.path = "/index.html" + ("?" + self.path.split("?", 1)[1] if "?" in self.path else "")
        return super().send_head()

    def log_message(self, fmt, *args):
        pass  # keep the console quiet


def serve(port):
    handler = functools.partial(Handler, directory=str(ROOT))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    url = f"http://127.0.0.1:{port}/"
    print(f"\n== Site: {url}  (press Ctrl+C to stop)")
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


def main():
    p = argparse.ArgumentParser(description="Run Cyber Watch locally.")
    p.add_argument("--collect", action="store_true", help="only collect news and update predictions")
    p.add_argument("--serve", action="store_true", help="only open the site")
    p.add_argument("--test", action="store_true", help="run the rule tests")
    p.add_argument("--port", type=int, default=8000)
    a = p.parse_args()
    if sys.version_info < (3, 10):
        sys.exit("Python 3.10 or newer is needed.")
    if a.test:
        sys.exit(subprocess.call([sys.executable, str(ROOT / "tests" / "run_all.py")], cwd=ROOT))
    if not a.serve:
        collect()
    if not a.collect:
        serve(a.port)


if __name__ == "__main__":
    main()
