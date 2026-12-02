import pytest

from nordic_desk import names
from nordic_desk.names import short_name


@pytest.mark.parametrize("full, short", [
    ("Example Semiconductor Manufacturing Company Limited", "Example Semiconductor Manufacturing"),
    ("The Sample & Gamble Company", "Sample & Gamble"),
    ("Widget Holdings, Inc.", "Widget"),
    ("Nordwidget Oyj", "Nordwidget"),
    ("Fjordco ASA", "Fjordco"),
    ("Brickworks AB (publ)", "Brickworks"),
    ("Tulip Holding N.V.", "Tulip"),
    ("Albion Foods plc", "Albion Foods"),
    ("Rhein Chemie SE", "Rhein Chemie"),
    ("Coastal Bank Abp", "Coastal Bank"),
    ("Fundco Nasdaq-100 II UCITS ETF Acc", "Fundco Nasdaq-100"),
    ("Fundco S&P 500 Information Technology Sector UCITS ETF USD (Acc)", "Fundco S&P 500 IT"),
    ("Fundco MSCI Emerging Markets UCITS ETF USD (Dist)", "Fundco MSCI EM"),
    ("Fundco S&P 500 Health Care Sector UCITS ETF", "Fundco S&P 500 Health Care"),
    ("Fundco Core MSCI World UCITS ETF USD (Acc)", "Fundco Core MSCI World"),
    ("Example Select Sector SPDR Fund", "Example Select Sector SPDR"),
])
def test_short_name_strips_legal_forms_and_fund_noise(full, short):
    assert short_name(full) == short


def test_short_name_keeps_short_or_missing_names():
    assert short_name("Kone") == "Kone"
    assert short_name("") == ""
    assert short_name(None) is None


def test_short_name_never_returns_empty():
    assert short_name("Holdings Inc.") == "Holdings"
    assert short_name("UCITS ETF") == "UCITS"


def test_override_wins(tmp_path, monkeypatch):
    p = tmp_path / "names.toml"
    p.write_text('[names]\nAAA = "Triple A"\n', encoding="utf-8")
    monkeypatch.setattr(names, "PATH", p)
    names.overrides.cache_clear()
    try:
        assert short_name("Very Long Example Company Limited", "AAA") == "Triple A"
        assert short_name("Very Long Example Company Limited", "BBB") == "Very Long Example"
    finally:
        names.overrides.cache_clear()


def test_missing_override_file_is_fine(tmp_path, monkeypatch):
    monkeypatch.setattr(names, "PATH", tmp_path / "none.toml")
    names.overrides.cache_clear()
    try:
        assert short_name("Widget Inc.", "WID") == "Widget"
    finally:
        names.overrides.cache_clear()
