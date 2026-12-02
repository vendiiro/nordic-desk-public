"""Demo mode for the public site: banner, no server-only features, no install files.

The demo is a plain static site. Searching, the Allocation basket and the Import page need the desk's own
server, so the pages say so instead of failing: a small shim answers every /api/ call with a polite error
the page scripts already show.
"""
from __future__ import annotations

import re
from pathlib import Path

BANNER = ('<div class="demo-banner" role="note" style="background:#1b222b;color:#f8fafc;font:14px/1.45 system-ui,sans-serif;'
          'padding:8px 16px;text-align:center">Demo: <b>simulated prices</b> and an <b>invented portfolio</b>, no real companies. '
          'Search, the Allocation basket and Import need the desk on your own computer. Not investment advice.</div>')
SHIM = ('<script>(()=>{const f=window.fetch;window.fetch=(u,o)=>String(u).startsWith("/api/")?Promise.resolve(new Response('
        'JSON.stringify({error:"Not available in the demo. Run the desk on your own computer."}),'
        '{status:501,headers:{"Content-Type":"application/json"}})):f(u,o)})();</script>')
SERVER_ONLY = ("import.html", "sw.js", "manifest.webmanifest", "icon-192.png", "icon-512.png")
_MANIFEST = re.compile(r'<link rel="manifest"[^>]*>')
_SW = re.compile(r"if \('serviceWorker' in navigator.*?\.catch\(\(\) => \{\}\);")
# The footers and notes say where numbers come from; in the demo they come from the simulation.
SOURCES = (("Yahoo annual statements", "simulated annual statements"), ("Or browse Yahoo lists", "Or browse lists"),
           ("companies Yahoo lists as", "companies listed as"), ("Yahoo has none", "the demo has none"),
           ("Yahoo Finance", "simulated data"), ("the Nordnet report", "the demo's invented holdings"),
           ("Nordnet report", "invented holdings"), ("Yahoo", "the data source"))
_IMPORT = re.compile(r'<a href="(?:\.\./)?import\.html"[^>]*>Import</a>')


def active(root: Path = Path(".")) -> bool:
    """True inside the folder `nordic-desk demo` made (it leaves a marker file)."""
    from ..demo import MARKER
    return (Path(root) / MARKER).exists()


def demoize(html: str) -> str:
    if 'class="demo-banner"' in html:
        return html
    html = _SW.sub("", _MANIFEST.sub("", html))
    html = _IMPORT.sub("", html)
    for old, new in SOURCES:
        html = html.replace(old, new)
    return html.replace("<body>", "<body>\n" + BANNER + SHIM, 1)


def apply(site: Path) -> None:
    """Rewrite every page under `site` for the demo and delete the files that only make sense with a server."""
    site = Path(site)
    for name in SERVER_ONLY:
        (site / name).unlink(missing_ok=True)
    for f in site.rglob("*.html"):
        f.write_text(demoize(f.read_text(encoding="utf-8")), encoding="utf-8")
