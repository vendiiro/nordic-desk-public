"""Simulated market data for the public demo, served through a stand-in for the `yfinance` module.

The public demo must not carry anyone's real price data, so every company, ETF and price in it is invented and
generated here: a seeded random walk with a shared market factor, so correlations, drawdowns and verdicts look
like a real desk. The rest of the program is unchanged: `install()` puts a fake `yfinance` into `sys.modules`
and the normal `update`, `ideas` and `site` steps fetch from it. Nothing here touches the network.
"""
from __future__ import annotations

import sys
import types
import zlib
from dataclasses import dataclass

import numpy as np
import pandas as pd

ORIGIN = "2016-01-04"  # fixed start, so a longer run only adds days at the end


@dataclass(frozen=True)
class Co:
    name: str
    sector: str
    industry: str
    tech: bool
    beta: float
    drift: float   # yearly
    vol: float     # yearly, own part
    price: float   # price at the start
    kind: str = "EQUITY"
    currency: str = "USD"


UNIVERSE: dict[str, Co] = {
    "ROUTA": Co("Routa Systems", "Technology", "Software - Infrastructure", True, 1.25, 0.16, 0.22, 40),
    "SELKA": Co("Selka Semiconductors", "Technology", "Semiconductors", True, 1.5, 0.20, 0.30, 25),
    "PILVI": Co("Pilvi Cloud", "Technology", "Software - Application", True, 1.3, 0.18, 0.26, 55),
    "AALTO": Co("Aalto Networks", "Technology", "Communication Equipment", True, 1.1, 0.10, 0.24, 70),
    "KASTE": Co("Kaste Water", "Utilities", "Utilities - Regulated Water", False, 0.5, 0.06, 0.14, 60),
    "VIRTA": Co("Virta Grid", "Utilities", "Utilities - Regulated Electric", False, 0.6, 0.05, 0.15, 45),
    "HANKI": Co("Hanki Foods", "Consumer Defensive", "Packaged Foods", False, 0.55, 0.07, 0.15, 80),
    "TUISKU": Co("Tuisku Energy", "Energy", "Oil & Gas Integrated", False, 0.9, 0.05, 0.28, 50),
    "USVA": Co("Usva Health", "Healthcare", "Drug Manufacturers", False, 0.65, 0.09, 0.20, 90),
    "LAINE": Co("Laine Logistics", "Industrials", "Integrated Freight & Logistics", False, 1.0, 0.11, 0.21, 65),
    "NORMA": Co("Norma Bank", "Financial Services", "Banks - Diversified", False, 1.15, 0.09, 0.22, 35),
    "KUURA": Co("Kuura Retail", "Consumer Cyclical", "Specialty Retail", False, 1.2, 0.10, 0.25, 30),
    "GLOBX": Co("Globe Index Fund", "", "", False, 1.0, 0.08, 0.03, 100, kind="ETF"),
    "HEALX": Co("Health Sector Fund", "", "", False, 0.7, 0.08, 0.06, 80, kind="ETF"),
    "SPY": Co("Simulated Market Index", "", "", False, 1.0, 0.09, 0.0, 200, kind="ETF"),
    "^OMXH25": Co("Simulated Helsinki Index", "", "", False, 0.95, 0.07, 0.08, 1500, kind="INDEX", currency="EUR"),
}
MARKET_VOL = 0.15
MARKET_DRIFT = 0.0  # the shared factor has no drift of its own; each stock and the index carry theirs


def _days(end: pd.Timestamp | None = None) -> pd.DatetimeIndex:
    return pd.bdate_range(ORIGIN, (end or pd.Timestamp.today()).normalize())


def _rng(key: str) -> np.random.Generator:
    return np.random.default_rng(zlib.crc32(key.encode()))


def _market_returns(n: int) -> np.ndarray:
    r = _rng("market-factor1666")  # chosen so the simulated market ends each demo build in a healthy uptrend, not a drawdown
    r = r.normal(MARKET_DRIFT / 252, MARKET_VOL / np.sqrt(252), 6000)  # long enough for any run; the first n days never change
    return r[:n]


def ohlc(ticker: str, end: pd.Timestamp | None = None) -> pd.DataFrame:
    """Daily open/high/low/close for a demo ticker (or EURUSD=X)."""
    idx = _days(end)
    n = len(idx)
    if ticker == "EURUSD=X":
        z = np.cumsum(_rng(ticker).normal(0.0, 0.0012, n))
        close = 1.10 + 0.05 * np.sin(np.arange(n) / 260.0) + 0.5 * (z - z.mean()) / max(1.0, np.abs(z).max() * 4)
        o = np.r_[close[:1], close[:-1]]
        return pd.DataFrame({"Open": o, "High": np.maximum(o, close) * 1.0015, "Low": np.minimum(o, close) * 0.9985,
                             "Close": close, "Volume": 0}, index=idx)
    co = UNIVERSE[ticker]
    g = _rng(ticker)
    own = g.normal(0.0, co.vol / np.sqrt(252), 6000)[:n] if co.vol else 0.0
    r = co.drift / 252 - 0.5 * (co.beta * MARKET_VOL) ** 2 / 252 + co.beta * _market_returns(n) + own
    close = co.price * np.exp(np.cumsum(r))
    prev = np.r_[co.price, close[:-1]]
    gap = g.normal(0.0, 0.002, 6000)[:n]
    o = prev * np.exp(gap)
    span = (co.vol + co.beta * MARKET_VOL) / np.sqrt(252) * 0.5
    hi = np.maximum(o, close) * (1 + np.abs(g.normal(0.0, span, 6000)[:n]))
    lo = np.minimum(o, close) * (1 - np.abs(g.normal(0.0, span, 6000)[:n]))
    return pd.DataFrame({"Open": o, "High": hi, "Low": lo, "Close": close, "Volume": 1_000_000}, index=idx)


def last_price(ticker: str) -> float:
    return float(ohlc(ticker)["Close"].iloc[-1])


def info(ticker: str) -> dict:
    """The fields of Yahoo's `Ticker.info` that the desk reads."""
    if ticker == "EURUSD=X":
        return {"quoteType": "CURRENCY", "shortName": "EUR/USD (simulated)", "currency": "USD"}
    co = UNIVERSE.get(ticker)
    if co is None:
        return {}
    g = _rng("info-" + ticker)
    p = last_price(ticker)
    base = {"quoteType": co.kind, "shortName": co.name, "longName": co.name, "currency": co.currency,
            "financialCurrency": co.currency, "currentPrice": p, "regularMarketPrice": p}
    if co.kind != "EQUITY":
        return base
    return base | {
        "sector": co.sector, "industry": co.industry, "marketCap": float(g.uniform(2e10, 6e11)),
        "trailingPE": float(g.uniform(12, 38)), "forwardPE": float(g.uniform(11, 32)),
        "dividendYield": float(g.uniform(0.0, 0.04)),
        "earningsTimestamp": int((pd.Timestamp.today() + pd.Timedelta(days=int(g.integers(5, 70)))).timestamp()),
        "targetMeanPrice": p * float(g.uniform(0.95, 1.22)), "targetLowPrice": p * float(g.uniform(0.7, 0.9)),
        "targetHighPrice": p * float(g.uniform(1.25, 1.5)), "numberOfAnalystOpinions": int(g.integers(8, 35)),
        "returnOnEquity": float(g.uniform(0.06, 0.32)), "profitMargins": float(g.uniform(0.05, 0.28)),
        "debtToEquity": float(g.uniform(15, 140)), "freeCashflow": float(g.uniform(2e8, 2e10)),
        "revenueGrowth": float(g.uniform(-0.02, 0.18)),
    }


def income_stmt(ticker: str) -> pd.DataFrame:
    """Four years of revenue, net income and EPS, newest first (columns are year ends)."""
    g = _rng("fin-" + ticker)
    rev = float(g.uniform(2e9, 8e10))
    years = [pd.Timestamp(f"{pd.Timestamp.today().year - 1 - k}-12-31") for k in range(4)]
    growth = float(g.uniform(0.02, 0.15))
    revs = [rev / (1 + growth) ** k for k in range(4)]
    margin = float(g.uniform(0.06, 0.25))
    ni = [r * margin * float(g.uniform(0.9, 1.1)) for r in revs]
    shares = float(g.uniform(2e8, 3e9))
    return pd.DataFrame({y: {"Total Revenue": a, "Net Income": b, "Diluted EPS": b / shares} for y, a, b in zip(years, revs, ni)})


def recommendations(ticker: str) -> pd.DataFrame:
    g = _rng("rec-" + ticker)
    v = [int(x) for x in g.integers(0, 12, 5)]
    return pd.DataFrame([{"period": "0m", "strongBuy": v[0], "buy": v[1] + 3, "hold": v[2] + 2, "sell": v[3] % 3, "strongSell": v[4] % 2}])


class _Ticker:
    def __init__(self, ticker: str):
        self.ticker = ticker

    @property
    def info(self) -> dict:
        return info(self.ticker)

    @property
    def recommendations(self):
        return recommendations(self.ticker) if UNIVERSE.get(self.ticker, Co("", "", "", False, 0, 0, 0, 0)).kind == "EQUITY" else None

    @property
    def income_stmt(self):
        return income_stmt(self.ticker) if self.ticker in UNIVERSE else None

    @property
    def upgrades_downgrades(self):
        return pd.DataFrame()

    @property
    def splits(self):
        return pd.Series(dtype=float)

    @property
    def funds_data(self):
        raise Exception("No Fund data found")

    @property
    def news(self):
        return []


def download(ticker, start=None, auto_adjust=True, progress=False, **_):
    if ticker != "EURUSD=X" and ticker not in UNIVERSE:
        return pd.DataFrame()
    df = ohlc(ticker)
    return df[df.index >= pd.Timestamp(start)] if start else df


def install() -> None:
    """Make `import yfinance` give the simulated data. Call once at the start of a demo run."""
    m = types.ModuleType("yfinance")
    m.download = download
    m.Ticker = _Ticker
    m.Search = lambda text, max_results=20: types.SimpleNamespace(quotes=[])
    m.screen = lambda name, count=25: {"quotes": []}
    sys.modules["yfinance"] = m
