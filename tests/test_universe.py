import json

from nordic_desk import universe

NASDAQ = """Symbol|Security Name|Market Category|Test Issue|Financial Status|Round Lot Size|ETF|NextShares
AAPL|Apple Inc. - Common Stock|Q|N|N|100|N|N
QQQ|Invesco QQQ Trust, Series 1|G|N|N|100|Y|N
ZZZT|Test Co|Q|Y|N|100|N|N
File Creation Time: 1125202500:00||||||
"""
OTHER = """ACT Symbol|Security Name|Exchange|CQS Symbol|ETF|Round Lot Size|Test Issue|NASDAQ Symbol
XLP|Consumer Staples Select Sector SPDR Fund|P|XLP|Y|100|N|XLP
BRK.B|Berkshire Hathaway Inc. Class B|N|BRK.B|N|100|N|BRK-B
OLD|Old Test Corp|N|OLD|N|100|Y|OLD
BAC-P|Bank Pref|N|BAC-P|N|100|N|BAC-PL
WARR|Warrant|N|WARR|N|100|N|WARR+
File Creation Time: 1125202500:00||||||
"""


def items():
    return universe.parse(NASDAQ, OTHER)


def test_parse_drops_tests_and_footer_and_maps_yahoo_symbols():
    got = {i["symbol"]: i for i in items()}
    assert set(got) == {"AAPL", "QQQ", "XLP", "BRK-B"}  # Yahoo writes the class dot as a dash
    assert got["QQQ"]["etf"] and not got["AAPL"]["etf"] and got["XLP"]["exchange"] == "NYSE Arca"


def test_search_ranks_ticker_before_name_and_filters_kind():
    assert [r["symbol"] for r in universe.search(items(), "xlp")] == ["XLP"]
    assert [r["symbol"] for r in universe.search(items(), "consumer staples")] == ["XLP"]
    assert all(r["etf"] for r in universe.search(items(), "trust", kind="etf"))
    assert [r["symbol"] for r in universe.search(items(), "apple", kind="etf")] == []
    assert [r["symbol"] for r in universe.search(items(), "apple", kind="stock")] == ["AAPL"]
    assert universe.search(items(), "  ") == []


def test_search_limit_and_exact_ticker_first():
    many = [{"symbol": f"AB{i}", "name": f"Ab {i}", "etf": False, "exchange": "NYSE"} for i in range(50)] + [
        {"symbol": "AB", "name": "Zeta", "etf": False, "exchange": "NYSE"}]
    r = universe.search(many, "ab", limit=5)
    assert len(r) == 5 and r[0]["symbol"] == "AB"


def test_update_and_load_roundtrip(tmp_path):
    p = tmp_path / "us.json"
    n = universe.update(p, fetch=lambda url: NASDAQ if "nasdaqlisted" in url else OTHER, min_items=4)
    assert n == 4 and [i["symbol"] for i in universe.load(p)][:1] == ["AAPL"]
    assert json.loads(p.read_text())["fetched"]
    assert universe.load(tmp_path / "missing.json") == []


def test_update_refuses_an_empty_or_changed_file(tmp_path):
    p = tmp_path / "us.json"
    universe.update(p, fetch=lambda url: NASDAQ if "nasdaqlisted" in url else OTHER, min_items=4)
    try:
        universe.update(p, fetch=lambda url: "<html>blocked</html>", min_items=4)
        raise AssertionError("should refuse")
    except universe.UniverseError:
        pass
    assert len(universe.load(p)) == 4  # the stored list is kept


def test_parse_keeps_only_symbols_yahoo_can_load():
    syms = {i["symbol"] for i in items()}
    assert "WARR+" not in syms and "BAC-PL" not in syms and "ZZZT" not in syms


def test_update_writes_atomically(tmp_path):
    p = tmp_path / "us.json"
    universe.update(p, fetch=lambda url: NASDAQ if "nasdaqlisted" in url else OTHER, min_items=4)
    assert not list(tmp_path.glob("*.tmp"))
