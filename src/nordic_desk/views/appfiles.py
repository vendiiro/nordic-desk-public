"""Files that let a browser install Nordic Desk as an app: manifest, icons, a do-nothing service worker, and the old Aamu link."""
from __future__ import annotations

import json
import struct
import zlib

BG, FG = (47, 95, 168), (250, 251, 253)  # the Huurre accent on a near-white letter


def manifest() -> str:
    return json.dumps({
        "name": "Nordic Desk", "short_name": "Nordic Desk", "start_url": "/index.html", "scope": "/", "display": "standalone",
        "background_color": "#fafbfd", "theme_color": "#2f5fa8",
        "icons": [{"src": f"/icon-{n}.png", "sizes": f"{n}x{n}", "type": "image/png", "purpose": "any maskable"} for n in (192, 512)],
    }, indent=2)


def service_worker() -> str:
    # Pages hold fresh numbers, so nothing is cached: the worker only makes the browser treat the site as an installable app.
    return "self.addEventListener('install', () => self.skipWaiting());\nself.addEventListener('fetch', () => {});\n"


def icon(size: int) -> bytes:
    """A flat square with a letter N, drawn with the standard library only."""
    pad, stroke = size * 0.28, size * 0.11
    lo, hi = pad, size - pad
    rows = []
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            on = lo <= y <= hi and (lo <= x <= lo + stroke or hi - stroke <= x <= hi
                                    or abs((x - lo) - (y - lo) * (hi - lo) / (hi - lo)) <= stroke * 0.9 and lo <= x <= hi)
            row += bytes(FG if on else BG)
        rows.append(bytes(row))
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + chunk(b"IEND", b""))


MOVED = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Nordic Desk</title>
<script>try{localStorage.setItem('desk-theme','aamu')}catch(e){}location.replace('index.html')</script>
<meta http-equiv="refresh" content="0; url=index.html"></head>
<body><p>Aamu is now a theme of the home page. <a href="index.html">Open Nordic Desk</a>.</p></body></html>"""
