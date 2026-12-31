"""Which files of this folder a browser may open. Used by run.py and admin-panel/server.py.

Only the site's own pages, scripts, pictures and public data are on the list. Everything else (.env, API keys, the
database, article texts, settings, Python code, admin files) is refused, also when a new private file is added later."""
import os
import re
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parent
TOP_FILES = {"index.html", "404.html", "favicon.ico"}
FOLDERS = {"assets", "data", "live-monitor", "search", "search-page"}
TYPES = {".html", ".css", ".js", ".json", ".svg", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".woff", ".woff2",
         ".mp3", ".wav", ".ogg"}
PRIVATE_DATA = {"data/state.json"}  # the collector's own memory


def public_file(url_path):
    """The full path of the file for a web address, or None when it may not be opened or does not exist."""
    rel = unquote(urlparse(url_path).path).replace("\\", "/").strip("/") or "index.html"
    parts = rel.split("/")
    if any(p in ("", ".", "..") or p.startswith(".") or ":" in p or p != p.strip(" .") for p in parts):
        return None
    if len(parts) == 1 and rel not in TOP_FILES and rel not in FOLDERS:
        return None
    if len(parts) > 1 and parts[0] not in FOLDERS:
        return None
    full = ROOT.joinpath(*parts)
    if full.is_dir():
        full = full / "index.html"
    if full.suffix.lower() not in TYPES or rel.lower() in PRIVATE_DATA or not full.is_file():
        return None
    return full if full.resolve().is_relative_to(ROOT) else None


def own_address(host):
    """True when the page was opened by this computer's own address. Another website can point its name at 127.0.0.1 and
    would then look like this site to the browser; its name gives it away. More names (a server): CYBER_WATCH_HOSTS=a,b"""
    name = re.sub(r":\d+$", "", (host or "").strip().lower())
    return name in {"127.0.0.1", "localhost", "[::1]", *os.environ.get("CYBER_WATCH_HOSTS", "").lower().replace(" ", "").split(",")} - {""}


def is_page_address(url_path):
    """True for an address of the site's own tabs (/analysis, /weekly, ...): no file name, so a refresh shows the site."""
    return "." not in unquote(urlparse(url_path).path).rstrip("/").rsplit("/", 1)[-1]
