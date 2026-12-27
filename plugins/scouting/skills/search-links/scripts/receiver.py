#!/usr/bin/env python3
"""Local receiver: writes what a search page collected to disk, byte for byte.

The collectors keep their results in the page. Passing them through the model costs tokens and
risks a mistyped id, so the page hands them over itself: it navigates to
    http://127.0.0.1:<port>/<token>/?name=<engine>#<url-encoded JSON>
The fragment never leaves the machine; the page served here reads it and posts it back, and
this script writes raw-<engine>.json in the run folder. It never overwrites a file.

    python3 receiver.py --out RUN_FOLDER [--port 8765] [--idle 1800]

It prints the base URL to give to export.js, listens on the loopback interface only, accepts a
write only with its random token and from its own page, and exits after --idle seconds
without a request. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import secrets
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

MAX_BODY = 20 * 1024 * 1024
PAGE = b"""<!doctype html><meta charset="utf-8"><title>waiting</title><body>waiting<script>
const name = new URLSearchParams(location.search).get('name') || 'unnamed';
const data = decodeURIComponent(location.hash.slice(1));
fetch('save?name=' + encodeURIComponent(name), {method: 'POST', body: data})
  .then(r => r.text())
  .then(t => { document.title = t; document.body.textContent = t; history.replaceState(null, '', './'); });
</script>"""


def make_handler(out: Path, token: str, origin: str, state: dict):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # quiet: the run folder is the record
            pass

        def reply(self, code: int, body: bytes, kind: str = "text/plain; charset=utf-8") -> None:
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            state["last"] = time.monotonic()
            if urlparse(self.path).path != f"/{token}/":
                return self.reply(404, b"not found")
            self.reply(200, PAGE, "text/html; charset=utf-8")

        def do_POST(self):
            state["last"] = time.monotonic()
            url = urlparse(self.path)
            size = int(self.headers.get("Content-Length") or 0)
            if not 0 < size <= MAX_BODY:
                return self.reply(413, b"empty or too large")
            body = self.rfile.read(size)  # read before any refusal, so the sender gets the answer
            if url.path != f"/{token}/save" or self.headers.get("Origin") != origin:
                return self.reply(403, b"refused")
            try:
                entries = json.loads(body)
            except ValueError:
                return self.reply(400, b"not JSON")
            if not isinstance(entries, list):
                return self.reply(400, b"expected a JSON list")
            name = re.sub(r"[^a-z0-9-]", "", parse_qs(url.query).get("name", [""])[0].lower())[:40] or "unnamed"
            target, n = out / f"raw-{name}.json", 1
            while target.exists():
                n += 1
                target = out / f"raw-{name}-{n}.json"
            target.write_bytes(body)
            message = f"wrote {target.name}: {len(entries)} entries, {len(body)} bytes"
            print(message, flush=True)
            self.reply(200, message.encode())

    return Handler


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", required=True, type=Path, help="run folder; created if missing")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--idle", type=int, default=1800, help="exit after this many seconds without a request")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    token = secrets.token_urlsafe(9)
    origin = f"http://127.0.0.1:{args.port}"
    state = {"last": time.monotonic()}
    try:
        server = HTTPServer(("127.0.0.1", args.port), make_handler(args.out.resolve(), token, origin, state))
    except OSError as exc:
        print(f"cannot listen on {origin}: {exc}. Pass another --port.", file=sys.stderr)
        return 2
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"BASE {origin}/{token}/", flush=True)
    try:
        while time.monotonic() - state["last"] < args.idle:
            time.sleep(5)
    except KeyboardInterrupt:
        pass
    server.shutdown()
    print("stopped", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
