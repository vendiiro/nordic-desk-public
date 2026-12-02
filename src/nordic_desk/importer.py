"""Read Nordnet files of any supported kind and say what was found.

Kinds: the portfolio report PDF, a holdings CSV, and the daily-development CSV.
Nothing here writes to disk; files and their values are never copied anywhere.
"""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pandas as pd

from .config import Holdings, Instrument, Position
from .nordnet import parse_number, parse_report

# Header words per language; a holdings CSV needs a name and a quantity column plus a value.
ALIASES = {
    "name": ("nimi", "name", "namn", "navn", "värdepapper", "instrument", "arvopaperi"),
    "quantity": ("määrä", "quantity", "antal", "antall", "kpl"),
    "value": ("markkina-arvo", "market value", "marknadsvärde", "markedsverdi"),
    "cost": ("hankinta-arvo", "acquisition cost", "anskaffningsvärde", "anskaffelsesverdi", "hankintahinta"),
}
DEV_MARKERS = ("kertynyt tuotto", "cumulative", "kumulativ", "nettotalletukset", "net deposits", "nettoinsättningar")


class ImportError_(ValueError):
    """The file is not a layout we can read; the message says what to try."""


@dataclass(frozen=True)
class FileSummary:
    name: str
    kind: str
    rows: int


@dataclass
class ImportResult:
    holdings: Holdings | None = None
    history: pd.DataFrame | None = None
    unresolved: list[str] = field(default_factory=list)
    files: list[FileSummary] = field(default_factory=list)


def _decode(raw: bytes) -> str:
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def _rows(path: Path) -> list[list[str]]:
    text = _decode(path.read_bytes())
    head = text.splitlines()[0] if text.strip() else ""
    delim = max("\t;,", key=head.count)
    return [r for r in csv.reader(io.StringIO(text), delimiter=delim) if r and any(c.strip() for c in r)]


def _col(header: list[str], key: str) -> int | None:
    for i, h in enumerate(header):
        h = h.strip().lower()
        if any(h == a or h.startswith(a) for a in ALIASES[key]):
            return i
    return None


def detect_kind(path: str | Path) -> str:
    path = Path(path)
    if path.suffix.lower() == ".pdf" or path.read_bytes()[:5] == b"%PDF-":
        return "report_pdf"
    try:
        rows = _rows(path)
    except (UnicodeError, IndexError, csv.Error):
        return "unknown"
    if not rows:
        return "unknown"
    header = [h.strip().lower() for h in rows[0]]
    if any(any(m in h for m in DEV_MARKERS) for h in header):
        return "development_csv"
    if _col(header, "name") is not None and _col(header, "quantity") is not None and _col(header, "value") is not None:
        return "holdings_csv"
    return "unknown"


def _development(path: Path) -> pd.DataFrame:
    rows = _rows(path)[1:]
    return pd.DataFrame({
        "date": pd.to_datetime([r[0] for r in rows]),
        "value": [parse_number(r[1]) for r in rows],
        "deposits": [parse_number(r[6]) for r in rows],
    })


def _holdings_csv(path: Path, instruments: dict[str, Instrument], as_of: date) -> Holdings:
    rows = _rows(path)
    header = rows[0]
    n, q, v, c = (_col(header, k) for k in ("name", "quantity", "value", "cost"))
    positions = []
    for r in rows[1:]:
        inst = instruments.get(r[n].strip())
        positions.append(Position(
            name=r[n].strip(), ticker=inst.ticker if inst else None, quantity=parse_number(r[q]),
            value_eur=parse_number(r[v]), cost_eur=parse_number(r[c]) if c is not None and r[c].strip() else None,
        ))
    return Holdings(as_of, positions, 0.0)


def import_files(paths, instruments: dict[str, Instrument], as_of: date | None = None) -> ImportResult:
    res = ImportResult()
    for p in map(Path, paths):
        kind = detect_kind(p)
        if kind == "unknown":
            raise ImportError_(f"{p.name}: layout not recognised. Use the Nordnet portfolio report PDF or a CSV export with name, quantity and market value columns.")
        if kind == "report_pdf":
            res.holdings = parse_report(p, instruments)
            rows = len(res.holdings.positions)
        elif kind == "holdings_csv":
            res.holdings = _holdings_csv(p, instruments, as_of or date.today())
            rows = len(res.holdings.positions)
        else:
            res.history = _development(p)
            rows = len(res.history)
        res.files.append(FileSummary(p.name, kind, rows))
    if res.holdings:
        res.unresolved = [x.name for x in res.holdings.positions if not x.ticker]
    return res
