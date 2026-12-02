"""The public demo: the real desk built in its own folder from an invented portfolio and simulated prices.

    nordic-desk demo            # builds out/demo-public/out/site, offline

Nothing private is read and nothing is fetched. The folder gets a copy of the tracked config files (never
`*.local.*`), an invented universe of companies and a made-up holdings file, and its own data/ and out/. The weekly
refresh runs inside it with a stand-in for `yfinance` (`demofeed.py`) that simulates every price and company fact,
so no real market data is published.
"""
from __future__ import annotations

import datetime as dt
import json
import shutil
import subprocess
import sys
from pathlib import Path

from . import demofeed

MARKER = ".nordic-desk-demo"
DEFAULT_DIR = Path("out") / "demo-public"
RESERVED = ("config", "data", "out", "profiles")

# Invented example portfolio: invented companies, made-up quantities and euro values.
POSITIONS = (
    ("Routa Systems", "ROUTA", 12, 2400.0),
    ("Kaste Water", "KASTE", 15, 1600.0),
    ("Hanki Foods", "HANKI", 10, 1300.0),
    ("Tuisku Energy", "TUISKU", 14, 1100.0),
    ("Usva Health", "USVA", 6, 1000.0),
    ("Laine Logistics", "LAINE", 9, 900.0),
    ("Helsinki Index Fund", "^OMXH25", 4, 1500.0),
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


def write_universe(config: str | Path) -> None:
    """Replace the tracked watchlist, instrument, ideas and theme files with the invented universe."""
    config = Path(config)
    stocks = [t for t, c in demofeed.UNIVERSE.items() if c.kind == "EQUITY"]
    etfs = [t for t, c in demofeed.UNIVERSE.items() if c.kind == "ETF" and t != "SPY"]
    tech = [t for t in stocks if demofeed.UNIVERSE[t].tech]
    quote = lambda xs: ", ".join(f'"{x}"' for x in xs)  # noqa: E731
    (config / "watchlist.toml").write_text(
        "# Invented companies for the public demo.\n" f"tickers = [{quote(stocks)}]\n\ntech = [{quote(tech)}]\n", encoding="utf-8")
    inst = []
    for t, c in demofeed.UNIVERSE.items():
        if t in ("SPY",):
            continue
        name = "Helsinki Index Fund" if t == "^OMXH25" else c.name
        inst += [f'["{name}"]', f'ticker = "{t}"', f'currency = "{c.currency}"', f"tech = {str(c.tech).lower()}", 'note = ""', ""]
    (config / "instruments.toml").write_text("\n".join(inst), encoding="utf-8")
    (config / "ideas.toml").write_text(
        "# Invented ideas for the public demo.\n" f"diversify = [{quote(['HEALX', 'VIRTA', 'NORMA', 'KUURA'])}]\n"
        f"growth = [{quote(['SELKA', 'PILVI', 'AALTO'])}]\n", encoding="utf-8")
    (config / "themes.toml").write_text(
        "# Invented candidate pools for the public demo.\n\n[ai-chips]\ntech = true\n"
        'tickers = ["SELKA", "AALTO"]\n\n[software]\ntech = true\ntickers = ["PILVI", "ROUTA"]\n\n'
        '[healthcare]\ntickers = ["USVA", "HEALX"]\n\n[defensives]\ntickers = ["HANKI", "KASTE", "VIRTA"]\n\n'
        '[energy]\ntickers = ["TUISKU"]\n\n[financials]\ntickers = ["NORMA"]\n\n[consumer]\ntickers = ["KUURA"]\n',
        encoding="utf-8")
    (config / "names.toml").write_text("[names]\n", encoding="utf-8")


def _run(args: list[str], cwd: Path) -> int:
    code = "from nordic_desk.demofeed import install; install(); from nordic_desk.build import main; main()"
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
    write_universe(work / "config")
    write_holdings(work / "config" / "holdings.local.toml", today or dt.date.today().isoformat())
    (runner or _run)(["weekly"], work)
    f = work / "out" / "refreshed.json"
    failed = json.loads(f.read_text(encoding="utf-8")).get("failed", []) if f.exists() else ["weekly"]
    return {"site": work / "out" / "site", "failed": failed}
