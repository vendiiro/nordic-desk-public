import json
import tomllib

import pytest

from nordic_desk.importapi import ImportService, MAX_BYTES, UploadError

HOLD = "Nimi;Määrä;Markkina-arvo (EUR);Hankinta-arvo (EUR)\nExample Corp A;12;3 400,50;3 000,00\nSample World Index ETF;2,5;41,00;40,00\n"
UNI = [{"symbol": "SWI", "name": "Sample World Index ETF", "etf": True, "exchange": "NYSE Arca"}]


def svc(tmp_path):
    return ImportService(root=tmp_path, universe=lambda: UNI)


def test_preview_returns_tiles_rows_and_suggestions(tmp_path):
    out = svc(tmp_path).preview("demo", [("h.csv", HOLD.encode())])
    assert out["tiles"]["positions"] == 2
    assert round(out["tiles"]["value_eur"], 2) == 3441.5
    assert [r["name"] for r in out["rows"]] == ["Example Corp A", "Sample World Index ETF"]
    assert out["rows"][1]["suggestions"][0]["symbol"] == "SWI"
    assert out["unresolved"] == ["Example Corp A", "Sample World Index ETF"]
    assert out["files"][0]["kind"] == "holdings_csv"


def test_uploads_are_not_kept_on_disk(tmp_path):
    svc(tmp_path).preview("demo", [("h.csv", HOLD.encode())])
    assert not any(p.name == "h.csv" for p in tmp_path.rglob("*"))


def test_confirm_saves_holdings_and_choices_in_profile(tmp_path):
    s = svc(tmp_path)
    s.preview("demo", [("h.csv", HOLD.encode())])
    s.confirm("demo", {"Sample World Index ETF": "SWI", "Example Corp A": None})
    d = tomllib.loads((tmp_path / "profiles/demo/holdings.local.toml").read_text())
    assert [p.get("ticker") for p in d["position"]] == [None, "SWI"]
    inst = tomllib.loads((tmp_path / "profiles/demo/instruments.local.toml").read_text())
    assert inst["Sample World Index ETF"]["ticker"] == "SWI" and "Example Corp A" not in inst


def test_confirm_without_preview_fails(tmp_path):
    with pytest.raises(UploadError):
        svc(tmp_path).confirm("demo", {})


def test_oversize_and_bad_profile_rejected(tmp_path):
    with pytest.raises(UploadError):
        svc(tmp_path).preview("demo", [("h.csv", b"x" * (MAX_BYTES + 1))])
    with pytest.raises(ValueError):
        svc(tmp_path).preview("../x", [("h.csv", HOLD.encode())])


def test_unknown_layout_is_a_user_error(tmp_path):
    with pytest.raises(UploadError):
        svc(tmp_path).preview("demo", [("x.csv", b"foo;bar\n1;2\n")])


def test_preview_is_json_serialisable(tmp_path):
    json.dumps(svc(tmp_path).preview("demo", [("h.csv", HOLD.encode())]))
