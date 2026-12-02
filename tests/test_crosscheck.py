import pytest
import json

from nordic_desk import crosscheck

QUOTE = {"Global Quote": {"01. symbol": "MSFT", "05. price": "487.2000", "07. latest trading day": "2026-11-30"}}


def fake(payload, calls):
    def get(url, timeout=10):
        calls.append(url)
        return json.dumps(payload) if not isinstance(payload, Exception) else (_ for _ in ()).throw(payload)
    return get


def test_quote_parsed_and_only_the_symbol_and_key_go_out(tmp_path):
    calls = []
    q = crosscheck.quote("MSFT", key="K", get=fake(QUOTE, calls), root=tmp_path, today="2026-11-30")
    assert q == {"price": 487.2, "date": "2026-11-30", "source": "Alpha Vantage GLOBAL_QUOTE"}
    assert len(calls) == 1
    assert "symbol=MSFT" in calls[0] and "apikey=K" in calls[0] and "function=GLOBAL_QUOTE" in calls[0]


def test_second_call_same_day_comes_from_the_cache(tmp_path):
    calls = []
    get = fake(QUOTE, calls)
    crosscheck.quote("MSFT", key="K", get=get, root=tmp_path, today="2026-11-30")
    assert crosscheck.quote("MSFT", key="K", get=get, root=tmp_path, today="2026-11-30")["price"] == 487.2
    assert len(calls) == 1
    crosscheck.quote("MSFT", key="K", get=get, root=tmp_path, today="2026-12-01")
    assert len(calls) == 2


def test_no_key_helsinki_ticker_rate_limit_and_errors_give_none_without_raising(tmp_path):
    calls = []
    assert crosscheck.quote("MSFT", key=None, get=fake(QUOTE, calls), root=tmp_path, today="2026-11-30") is None
    assert crosscheck.quote("NOKIA.HE", key="K", get=fake(QUOTE, calls), root=tmp_path, today="2026-11-30") is None
    assert calls == []
    limit = {"Information": "Thank you for using Alpha Vantage! Our standard API rate limit is 25 requests per day."}
    assert crosscheck.quote("MSFT", key="K", get=fake(limit, calls), root=tmp_path, today="2026-11-30") is None
    assert crosscheck.quote("MSFT", key="K", get=fake(OSError("down"), []), root=tmp_path, today="2026-11-30") is None
    assert crosscheck.quote("MSFT", key="K", get=fake({"Global Quote": {}}, []), root=tmp_path, today="2026-11-30") is None


def test_live_calls_are_spaced_by_more_than_a_second(monkeypatch):
    now, slept = [100.0], []
    monkeypatch.setattr(crosscheck.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(crosscheck.time, "sleep", lambda s: (slept.append(s), now.__setitem__(0, now[0] + s)))
    monkeypatch.setattr(crosscheck, "_last", [0.0])

    class R:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return b"{}"

    monkeypatch.setattr(crosscheck, "urlopen", lambda *a, **k: R())
    crosscheck._http_get("https://example.test/a")
    now[0] += 0.2
    crosscheck._http_get("https://example.test/b")
    assert len(slept) == 1 and slept[0] == pytest.approx(crosscheck.GAP - 0.2)
