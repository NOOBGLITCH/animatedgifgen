#!/usr/bin/env python3
"""FlowGIF Studio local server: static app + short links + hosted GIF files.

Run:  python3 server.py [port]     (default 8000, bind 127.0.0.1)
Endpoints:
  GET  /                -> the app (index.html)
  POST /api/shorten     -> JSON {"wf": "<encoded>"}  =>  {"id","url"}  (short workflow link)
  GET  /r/<id>          -> 302 redirect to /?wf=<stored>&dl=gif (dl param passes through)
  POST /api/upload-gif?name=<slug>   (raw GIF bytes) => {"url": "/g/<name>.gif"}
  GET  /g/<name>.gif    -> the GIF file (Content-Type: image/gif, usable in <img src>)
Short links and GIFs persist in links.json / generated/ next to this file.
"""
import json, random, re, string, sys
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs

ROOT = Path(__file__).resolve().parent
LINKS_FILE = ROOT / "links.json"
GEN_DIR = ROOT / "generated"
GEN_DIR.mkdir(exist_ok=True)
ALPHABET = string.ascii_letters + string.digits

def load_links():
    try: return json.loads(LINKS_FILE.read_text())
    except Exception: return {}

def save_links(d):
    LINKS_FILE.write_text(json.dumps(d))

def short_id(links):
    while True:
        cand = "".join(random.choices(ALPHABET, k=6))
        if cand not in links: return cand

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROOT), **kw)

    def log_message(self, fmt, *args):
        sys.stderr.write("[flowgif] %s\n" % (fmt % args))

    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        if parsed.path == "/api/shorten":
            try:
                payload = json.loads(body or b"{}")
                wf = payload.get("wf", "")
                if not wf: return self._json(400, {"error": "missing wf"})
                gif = re.sub(r"[^A-Za-z0-9-_]+", "-", str(payload.get("gif", ""))).strip("-")
                if gif and not gif.endswith(".gif"): gif += ".gif"
                links = load_links(); sid = short_id(links)
                links[sid] = {"wf": wf, "gif": gif} if gif else wf
                save_links(links)
                return self._json(200, {"id": sid, "url": f"/r/{sid}"})
            except Exception as e:
                return self._json(500, {"error": str(e)})
        if parsed.path == "/api/upload-gif":
            name = (parse_qs(parsed.query).get("name") or ["flowgif"])[0]
            name = re.sub(r"[^A-Za-z0-9-_]+", "-", name).strip("-")[:60] or "flowgif"
            if not name.endswith(".gif"): name += ".gif"
            if not body.startswith(b"GIF8"): return self._json(400, {"error": "not a GIF"})
            (GEN_DIR / name).write_bytes(body)
            return self._json(200, {"url": f"/g/{name}", "name": name})
        return self._json(404, {"error": "not found"})

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        if path.startswith("/r/"):
            sid = path[3:].strip("/")
            if sid.endswith(".gif"): sid = sid[:-4]
            entry = load_links().get(sid)
            if not entry: return self._json(404, {"error": "unknown short link"})
            wf = entry if isinstance(entry, str) else entry.get("wf", "")
            gif = "" if isinstance(entry, str) else entry.get("gif", "")
            qs = parse_qs(parsed.query)
            # Direct image: serve the stored GIF bytes (works in <img src=".../r/ID">)
            if gif and not gif.endswith(".gif"): gif += ".gif"
            if gif and qs.get("app", [""])[0] != "1":
                f = GEN_DIR / Path(gif).name
                if f.exists():
                    data = f.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", "image/gif")
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Cache-Control", "public, max-age=86400")
                    if qs.get("dl", [""])[0] == "download":
                        self.send_header("Content-Disposition", f'attachment; filename="{Path(gif).name}"')
                    self.end_headers()
                    self.wfile.write(data)
                    return
            dl = qs.get("dl", ["gif"])[0]
            self.send_response(302)
            self.send_header("Location", f"/?wf={wf}&dl={dl}")
            self.end_headers()
            return
        if path.startswith("/g/"):
            name = Path(path[3:]).name
            f = GEN_DIR / name
            if not f.exists() or f.suffix != ".gif":
                return self._json(404, {"error": "no such gif"})
            data = f.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "image/gif")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "public, max-age=86400")
            self.end_headers()
            self.wfile.write(data)
            return
        super().do_GET()

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print(f"FlowGIF Studio: http://127.0.0.1:{port}/")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
