import pytest

from nordic_desk.screens import (acquirers_multiple, conservative_formula, magic_formula, normalise_statements, piotroski,
                                 rank_best_first)

PREV = {"net_income": 50, "cfo": 60, "assets": 1000, "ltd": 300, "cur_assets": 400, "cur_liabs": 300, "shares": 100,
        "gross_profit": 400, "revenue": 1000}
CUR_GOOD = {"net_income": 80, "cfo": 120, "assets": 1050, "ltd": 250, "cur_assets": 500, "cur_liabs": 300, "shares": 100,
            "gross_profit": 540, "revenue": 1200}


def test_piotroski_all_nine_pass():
    r = piotroski(CUR_GOOD, PREV)
    assert r["score"] == 9 and r["available"] == 9 and all(r["checks"].values())


def test_piotroski_each_failure_counts():
    bad = {**CUR_GOOD, "net_income": -5, "cfo": -1, "shares": 120}
    r = piotroski(bad, PREV)
    assert r["checks"]["roa_positive"] is False and r["checks"]["cfo_positive"] is False
    assert r["checks"]["no_new_shares"] is False and r["checks"]["roa_up"] is False
    assert r["score"] == 5  # accruals, leverage, current ratio, gross margin and asset turnover still pass


def test_piotroski_score_is_none_with_too_little_data():
    r = piotroski({"net_income": 80}, {"net_income": 50})
    assert r["score"] is None and r["available"] < 7


def test_rank_best_first_handles_ties_and_missing():
    ranks = rank_best_first({"A": 3.0, "B": 3.0, "C": 1.0, "D": None}, higher_is_better=True)
    assert ranks == {"A": 1.5, "B": 1.5, "C": 3.0}  # a missing value gets no rank, never a made-up one
    low = rank_best_first({"A": 3.0, "B": 1.0}, higher_is_better=False)
    assert low == {"B": 1.0, "A": 2.0}


def test_magic_formula_orders_by_summed_rank():
    rows = {"X": {"ebit": 100, "ev": 500, "nwc": 100, "nfa": 100, "sector": "Industrials"},   # EY .20, ROC .50
            "Y": {"ebit": 50, "ev": 1000, "nwc": 200, "nfa": 300, "sector": "Industrials"},   # EY .05, ROC .10
            "Z": {"ebit": 80, "ev": 400, "nwc": 100, "nfa": 100, "sector": "Industrials"},    # EY .20, ROC .40
            "F": {"ebit": 90, "ev": 300, "nwc": 50, "nfa": 50, "sector": "Financial Services"}}
    out = magic_formula(rows)
    assert [r["ticker"] for r in out] == ["X", "Z", "Y"]  # the financial is left out, as in the original method
    assert out[0]["earnings_yield"] == pytest.approx(0.2) and out[0]["return_on_capital"] == pytest.approx(0.5)


def test_magic_formula_drops_negative_capital_and_missing():
    rows = {"A": {"ebit": 10, "ev": 100, "nwc": -50, "nfa": 20, "sector": "Industrials"},
            "B": {"ebit": None, "ev": 100, "nwc": 10, "nfa": 20, "sector": "Industrials"}}
    assert magic_formula(rows) == []


def test_acquirers_multiple_lowest_first_positive_ebit_only():
    rows = {"A": {"ebit": 100, "ev": 800}, "B": {"ebit": 100, "ev": 500}, "C": {"ebit": -20, "ev": 100}, "D": {"ebit": 50, "ev": None}}
    out = acquirers_multiple(rows)
    assert [r["ticker"] for r in out] == ["B", "A"] and out[0]["multiple"] == pytest.approx(5.0)


def test_conservative_formula_combines_three_signals():
    rows = {"A": {"vol": 0.15, "net_payout_yield": 0.05, "momentum": 0.10},
            "B": {"vol": 0.30, "net_payout_yield": 0.01, "momentum": 0.40},
            "C": {"vol": 0.20, "net_payout_yield": 0.04, "momentum": 0.05}}
    out = conservative_formula(rows)
    assert [r["ticker"] for r in out][0] == "A" and len(out) == 3
    assert conservative_formula({"A": {"vol": None, "net_payout_yield": 0.05, "momentum": 0.1}}) == []


def test_normalise_statements_pairs_years_newest_first():
    income = {"2025-12-31": {"Net Income": 80.0, "Total Revenue": 1200.0, "Gross Profit": 480.0, "EBIT": 150.0},
              "2024-12-31": {"Net Income": 50.0, "Total Revenue": 1000.0, "Gross Profit": 400.0, "EBIT": 90.0}}
    balance = {"2025-12-31": {"Total Assets": 1050.0, "Long Term Debt": 250.0, "Current Assets": 500.0,
                              "Current Liabilities": 300.0, "Ordinary Shares Number": 100.0, "Net PPE": 200.0},
               "2024-12-31": {"Total Assets": 1000.0}}
    cash = {"2025-12-31": {"Operating Cash Flow": 120.0}, "2024-12-31": {"Operating Cash Flow": 60.0}}
    years = normalise_statements(income, balance, cash)
    assert [y["year_end"] for y in years] == ["2025-12-31", "2024-12-31"]
    assert years[0]["net_income"] == 80.0 and years[0]["cfo"] == 120.0 and years[0]["ltd"] == 250.0 and years[0]["nfa"] == 200.0
    assert years[1]["ltd"] is None  # a missing line stays missing, never zero
