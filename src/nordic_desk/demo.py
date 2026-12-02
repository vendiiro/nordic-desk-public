"""The public demo: the real desk built in its own folder from an invented portfolio and real public prices.

    nordic-desk demo            # fetches public prices, builds out/demo-public/out/site

Nothing private is read. The folder gets a copy of the tracked config files (never `*.local.*`), a made-up
holdings file, and its own data/ and out/, and the weekly refresh runs inside it. Prices are real public data
(Yahoo, daily open/high/low/close); the portfolio and the amounts are invented and say so.
"""
from __future__ import annotations

import datetime as dt
import json
import shutil
import subprocess
import sys
from pathlib import Path

MARKER = ".nordic-desk-demo"
DEFAULT_DIR = Path("out") / "demo-public"
RESERVED = ("config", "data", "out", "profiles")

# Invented example portfolio: well-known tickers, made-up quantities and euro values.
POSITIONS = (
    ("Microsoft", "MSFT", 6, 2400.0),
    ("Apple", "AAPL", 10, 2100.0),
    ("Alphabet A", "GOOGL", 8, 1300.0),
    ("JPMorgan Chase", "JPM", 5, 1100.0),
    ("Exxon Mobil", "XOM", 9, 900.0),
    ("Costco", "COST", 1, 800.0),
    ("Eli Lilly", "LLY", 1, 700.0),
    ("Nordnet Suomi Indeksi", "^OMXH25", 4, 1500.0),
)
CASH_EUR = 400.0


def write_holdings(path: str | Path, as_of: str) -> None:
    lines = ["# Invented example portfolio for the public demo. Not anyone's holdings.",
             f"as_of = {as_of}", f"cash_eur = {CASH_EUR}", ""]
    for name, ticker, qty, value in POSITIONS:
        lines += ["[[position]]", f'name = "{name}"', f'ticker = "{ticker}"', f"quantity = {qty}",
                  f"value_eur = {value}", ""]
    Path(path).write_text("\n".join(lines), encoding="utf-8")


def copy_config(src: str | Path, dst: str | Path) -> None:
    """Copy the tracked config files; anything with `.local.` in its name is private and stays behind."""
    dst = Path(dst)
    dst.mkdir(parents=True, exist_ok=True)
    for f in Path(src).iterdir():
        if f.is_file() and ".local." not in f.name:
            shutil.copy2(f, dst / f.name)


def _run(args: list[str], cwd: Path) -> int:
    code = "from nordic_desk.build import main; main()"
    return subprocess.run([sys.executable, "-c", code, *args], cwd=cwd).returncode


def run_demo(work: Path = DEFAULT_DIR, config: str | Path = "config", runner=None, today: str | None = None) -> dict:
    """Build the demo in `work` (its own config/, data/, out/). Returns the site folder and the failed steps."""
    work = Path(work)
    here = Path.cwd().resolve()
    if work.resolve() == here or work.resolve() in [(here / r).resolve() for r in RESERVED]:
        raise ValueError(f"{work} holds real files; pick another folder for the demo")
    if work.exists() and any(work.iterdir()) and not (work / MARKER).exists():
        raise ValueError(f"{work} was not made by `nordic-desk demo`; pick an empty or new folder")
    work.mkdir(parents=True, exist_ok=True)
    (work / MARKER).write_text("invented portfolio, public prices\n", encoding="utf-8")
    shutil.rmtree(work / "config", ignore_errors=True)  # a stale copy must not keep an old private file
    copy_config(config, work / "config")
    write_holdings(work / "config" / "holdings.local.toml", today or dt.date.today().isoformat())
    (runner or _run)(["weekly"], work)
    f = work / "out" / "refreshed.json"
    failed = json.loads(f.read_text(encoding="utf-8")).get("failed", []) if f.exists() else ["weekly"]
    return {"site": work / "out" / "site", "failed": failed}
