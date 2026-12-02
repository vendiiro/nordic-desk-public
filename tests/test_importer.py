import pytest

from nordic_desk.config import Instrument
from nordic_desk.importer import ImportError_, detect_kind, import_files

DEV_HEADER = "Päivämäärä\tArvo yhteensä (EUR)\tPäiväkohtainen kehitys (%)\tKertynyt tuotto (%)\tPäiväkohtainen kehitys (EUR)\tKertynyt tuotto (EUR)\tNettotalletukset (EUR)"
DEV_ROWS = ["2024-01-05\t100,00\t0,00%\t0,00%\t0,00\t0,00\t100,00", "2024-01-12\t112,50\t1,00%\t1,00%\t1,00\t1,00\t110,00"]
HOLD_FI = "Nimi;Määrä;Markkina-arvo (EUR);Hankinta-arvo (EUR)\nExample Corp A;12;3 400,50;3 000,00\nSample ETF;2,5;41,00;40,00\n"
HOLD_EN = "Name,Quantity,Market value (EUR),Acquisition cost (EUR)\nExample Corp A,12,3400.50,3000.00\n"
INST = {"Example Corp A": Instrument("Example Corp A", "EXA", "EUR", False, "")}


def dev_file(tmp_path, enc, name="dev.csv"):
    p = tmp_path / name
    p.write_bytes(("\n".join([DEV_HEADER, *DEV_ROWS]) + "\n").encode(enc))
    return p


@pytest.mark.parametrize("enc", ["utf-16", "utf-8-sig", "utf-8"])
def test_development_csv_any_encoding(tmp_path, enc):
    p = dev_file(tmp_path, enc)
    assert detect_kind(p) == "development_csv"
    r = import_files([p], INST)
    assert r.history is not None and list(r.history["value"]) == [100.0, 112.5]
    assert r.holdings is None


def test_holdings_csv_finnish_semicolon(tmp_path):
    p = tmp_path / "h.csv"
    p.write_text(HOLD_FI, encoding="utf-8")
    assert detect_kind(p) == "holdings_csv"
    r = import_files([p], INST)
    names = [x.name for x in r.holdings.positions]
    assert names == ["Example Corp A", "Sample ETF"]
    assert r.holdings.positions[0].value_eur == 3400.5 and r.holdings.positions[0].cost_eur == 3000.0
    assert r.holdings.positions[1].quantity == 2.5


def test_holdings_csv_english_comma(tmp_path):
    p = tmp_path / "h.csv"
    p.write_text(HOLD_EN, encoding="utf-8")
    r = import_files([p], INST)
    assert r.holdings.positions[0].quantity == 12


def test_unresolved_names_listed(tmp_path):
    p = tmp_path / "h.csv"
    p.write_text(HOLD_FI, encoding="utf-8")
    r = import_files([p], INST)
    assert "Sample ETF" in r.unresolved


def test_unknown_file_raises_clear_error(tmp_path):
    p = tmp_path / "x.csv"
    p.write_text("foo;bar\n1;2\n", encoding="utf-8")
    assert detect_kind(p) == "unknown"
    with pytest.raises(ImportError_):
        import_files([p], {})


def test_file_summaries(tmp_path):
    r = import_files([dev_file(tmp_path, "utf-16")], {})
    assert r.files[0].kind == "development_csv" and r.files[0].rows == 2
