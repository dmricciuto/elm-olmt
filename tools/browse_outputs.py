"""Read-only, localhost-facing browser for an OLMT Docker output mount.

The Docker launcher mounts the output volume read-only and publishes this
server only on the host loopback interface. This module uses only the Python
standard library so the existing ELM image does not need to be rebuilt.
"""

from __future__ import annotations

import argparse
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import mimetypes
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit


IMAGES = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}
VIEWABLE = IMAGES | {".pdf", ".nc"}
PAGE_SIZE = 120


def entry_sort_key(path: Path) -> tuple:
    """Put the most recently modified outputs first, including folders."""
    return -path.stat().st_mtime_ns, path.name.casefold()


def safe_path(root: Path, relative: str) -> Path:
    """Resolve a browser path without allowing escape through .. or symlinks."""
    candidate = (root / relative.lstrip("/")).resolve()
    if candidate != root and root not in candidate.parents:
        raise PermissionError("Path is outside the output directory")
    return candidate


def browser_url(relative: Path, search: str = "", page: int = 1) -> str:
    fields = ["path=" + quote(relative.as_posix())]
    if search:
        fields.append("q=" + quote(search))
    if page > 1:
        fields.append("page=" + str(page))
    return "/?" + "&".join(fields)


def file_url(relative: Path) -> str:
    return "/file/" + quote(relative.as_posix(), safe="/")


def make_handler(root: Path) -> type[BaseHTTPRequestHandler]:
    root = root.resolve()

    class BrowserHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            parsed = urlsplit(self.path)
            try:
                if parsed.path.startswith("/file/"):
                    self.serve_file(unquote(parsed.path.removeprefix("/file/")))
                elif parsed.path == "/":
                    params = parse_qs(parsed.query)
                    relative = params.get("path", [""])[0]
                    search = params.get("q", [""])[0].strip()[:100]
                    try:
                        page = max(1, int(params.get("page", ["1"])[0]))
                    except ValueError:
                        page = 1
                    self.serve_directory(relative, search, page)
                else:
                    self.send_error(404)
            except PermissionError:
                self.send_error(403)
            except FileNotFoundError:
                self.send_error(404)

        def serve_file(self, relative: str) -> None:
            path = safe_path(root, relative)
            if not path.is_file() or path.suffix.lower() not in VIEWABLE:
                raise FileNotFoundError(relative)
            content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(path.stat().st_size))
            disposition = "attachment" if path.suffix.lower() == ".nc" else "inline"
            self.send_header("Content-Disposition", disposition)
            self.send_header("X-Content-Type-Options", "nosniff")
            if path.suffix.lower() == ".svg":
                self.send_header("Content-Security-Policy", "sandbox; default-src 'none'")
            self.end_headers()
            with path.open("rb") as source:
                while chunk := source.read(1024 * 1024):
                    self.wfile.write(chunk)

        def serve_directory(self, relative: str, search: str, page: int) -> None:
            path = safe_path(root, relative)
            if not path.is_dir():
                raise FileNotFoundError(relative)
            rel = path.relative_to(root)
            entries = []
            for child in path.iterdir():
                if child.name.startswith("."):
                    continue
                try:
                    safe_path(root, str(child.relative_to(root)))
                except PermissionError:
                    continue
                if child.is_dir() or (child.is_file() and child.suffix.lower() in VIEWABLE):
                    if search.casefold() in child.name.casefold():
                        entries.append(child)
            entries.sort(key=entry_sort_key)
            total = len(entries)
            selected = entries[(page - 1) * PAGE_SIZE:page * PAGE_SIZE]

            crumbs = ['<a href="/">Outputs</a>']
            for i, part in enumerate(rel.parts):
                crumbs.append(f'<a href="{browser_url(Path(*rel.parts[:i + 1]))}">{escape(part)}</a>')
            items = []
            for child in selected:
                child_rel = child.relative_to(root)
                label = escape(child.name)
                if child.is_dir():
                    href = browser_url(child_rel)
                    items.append(f'<a class="folder" href="{href}"><span class="icon">📁</span><span>{label}</span></a>')
                else:
                    href = file_url(child_rel)
                    if child.suffix.lower() == ".nc":
                        items.append(f'<a class="netcdf" href="{href}" download><span class="icon">📄</span><span>{label}</span></a>')
                        continue
                    if child.suffix.lower() == ".pdf":
                        preview = '<span class="file-badge">PDF</span>'
                    else:
                        preview = f'<img src="{href}" alt="" loading="lazy">'
                    items.append(f'<a class="plot" href="{href}" target="_blank" rel="noopener">{preview}<span>{label}</span></a>')
            empty = ('<p class="empty">No supported files or folders match here.</p>'
                     if not items else '')

            previous = browser_url(rel, search, page - 1) if page > 1 else ""
            following = browser_url(rel, search, page + 1) if page * PAGE_SIZE < total else ""
            pages = '<nav class="pages">'
            if previous:
                pages += f'<a href="{previous}">← Previous</a>'
            pages += f'<span>{(page - 1) * PAGE_SIZE + 1 if total else 0}–{min(page * PAGE_SIZE, total)} of {total}</span>'
            if following:
                pages += f'<a href="{following}">Next →</a>'
            pages += '</nav>'
            html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>OLMT outputs</title><style>
:root {{ color-scheme: light dark; font-family: system-ui, sans-serif; }}
body {{ max-width: 1500px; margin: 0 auto; padding: 1.4rem; }}
a {{ color: inherit; }}
header {{ display: flex; flex-wrap: wrap; gap: 1rem; justify-content: space-between; align-items: center; margin-bottom: 1.2rem; }}
.crumbs {{ display: flex; flex-wrap: wrap; gap: .5rem; word-break: break-word; }}
form {{ display: flex; gap: .4rem; }}
input, button {{ font: inherit; padding: .4rem .6rem; }}
.entries {{ display: grid; grid-template-columns: repeat(auto-fill,minmax(210px,1fr)); gap: .9rem; }}
.folder, .netcdf {{ grid-column: 1 / -1; display: flex; gap: .7rem; align-items: center; padding: .55rem .7rem; border: 1px solid #8886; border-radius: .4rem; text-decoration: none; overflow-wrap: anywhere; }}
.folder:hover, .plot:hover {{ background: #8882; }}
.icon {{ font-size: 1.4rem; }}
.plot {{ display: flex; flex-direction: column; gap: .5rem; min-width: 0; padding: .55rem; border: 1px solid #8886; border-radius: .4rem; text-decoration: none; overflow-wrap: anywhere; }}
.plot img, .file-badge {{ width: 100%; height: 160px; object-fit: contain; background: #8882; border-radius: .2rem; }}
.file-badge {{ display: grid; place-items: center; font-weight: bold; font-size: 2rem; }}
.netcdf:hover {{ background: #8882; }}
.pages {{ display: flex; justify-content: space-between; gap: 1rem; margin: 1rem 0; }}
.empty {{ opacity: .7; }}
</style></head><body>
<header><nav class="crumbs" aria-label="Breadcrumb">{' / '.join(crumbs)}</nav>
<form method="get" action="/"><input type="hidden" name="path" value="{escape(rel.as_posix(), quote=True)}">
<input name="q" value="{escape(search, quote=True)}" placeholder="Filter this folder" aria-label="Filter this folder"><button>Filter</button></form></header>
<main><p>Newest first</p><section class="entries">{''.join(items)}</section>{empty}</main>{pages}
</body></html>"""
            encoded = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'unsafe-inline'; img-src 'self'")
            self.end_headers()
            self.wfile.write(encoded)

    return BrowserHandler


def main() -> None:
    parser = argparse.ArgumentParser(description="Browse OLMT plots and NetCDF files in a read-only web gallery")
    parser.add_argument("--root", type=Path, default=Path("/output"))
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    if not root.is_dir():
        parser.error(f"not a directory: {root}")
    server = ThreadingHTTPServer((args.host, args.port), make_handler(root))
    print(f"Browsing {root} at http://{args.host}:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
