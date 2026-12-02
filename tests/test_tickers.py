import tomllib

import pytest

from nordic_desk.config import Holdings, Position
from nordic_desk.tickers import apply_choices, suggest, save_choice

UNI = [
    {"symbol": "EXA", "name": "Example Corp A Common Stock", "etf": False, "exchange": "Nasdaq"},
    {"symbol": "SWI", "name": "Sample World Index ETF", "etf": True, "exchange": "NYSE Arca"},
    {"symbol": "ZZZ", "name": "Unrelated Holdings", "etf": False, "exchange": "NYSE"},
]


def test_suggest_by_name_words_only_ticker_searched():
    out = suggest("Sample World Index ETF", UNI)
    assert [s["symbol"] for s in out] == ["SWI"]


def test_suggest_nothing_for_gibberish():
    assert suggest("Qwerty Plonk", UNI) == []


def test_save_choice_writes_local_file_and_loads_back(tmp_path):
    f = tmp_path / "instruments.local.toml"
    save_choice(f, "Sample ETF", "SWI.DE", currency="EUR")
    save_choice(f, "Second \"Odd\" Name", "EXA")
    d = tomllib.loads(f.read_text(encoding="utf-8"))
    assert d["Sample ETF"] == {"ticker": "SWI.DE", "currency": "EUR", "tech": False, "note": ""}
    assert d['Second "Odd" Name']["currency"] == "USD"


def test_save_choice_replaces_existing(tmp_path):
    f = tmp_path / "i.toml"
    save_choice(f, "A", "X1")
    save_choice(f, "A", "X2")
    assert tomllib.loads(f.read_text())["A"]["ticker"] == "X2"


def test_unsafe_ticker_rejected(tmp_path):
    with pytest.raises(ValueError):
        save_choice(tmp_path / "i.toml", "A", 'X"\n[evil]')


def test_apply_choices_fills_tickers():
    from datetime import date
    h = Holdings(date(2026, 1, 1), [Position("A", None, 1, 10.0, None), Position("B", "BB", 1, 5.0, None)], 0.0)
    out = apply_choices(h, {"A": "AA"})
    assert [p.ticker for p in out.positions] == ["AA", "BB"]
