import json
from pathlib import Path

import pytest

from nordic_desk import demo
from nordic_desk.config import load_holdings


def test_demo_holdings_is_a_valid_invented_portfolio(tmp_path):
    f = tmp_path / "holdings.local.toml"
    demo.write_holdings(f, as_of="2026-12-02")
    h = load_holdings(f)
    tickers = [p.ticker for p in h.positions]
    assert len(tickers) >= 6 and len(set(tickers)) == len(tickers)
    assert "^OMXH25" in tickers  # a Helsinki line, so the euro and Nordic parts show
    assert all(p.value_eur > 0 and p.quantity > 0 for p in h.positions)
    assert f.read_text(encoding="utf-8").startswith("# Invented example portfolio")


def test_copy_config_skips_private_files(tmp_path):
    src, dst = tmp_path / "config", tmp_path / "work" / "config"
    src.mkdir()
    for name in ("watchlist.toml", "analysis.toml", "holdings.local.toml", "interests.local.toml",
                 "allocation.local.toml", "holdings.example.toml"):
        (src / name).write_text("x = 1\n", encoding="utf-8")
    demo.copy_config(src, dst)
    assert sorted(p.name for p in dst.iterdir()) == ["analysis.toml", "holdings.example.toml", "watchlist.toml"]


def test_run_demo_builds_in_its_own_folder_in_order(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "watchlist.toml").write_text('tickers = ["AAPL"]\n', encoding="utf-8")
    (tmp_path / "config" / "holdings.local.toml").write_text('as_of = 2020-01-01\nPRIVATE = "never copied"\n', encoding="utf-8")
    calls = []

    def runner(args, cwd):
        calls.append((list(args), Path(cwd)))
        (Path(cwd) / "out").mkdir(exist_ok=True)
        (Path(cwd) / "out" / "refreshed.json").write_text(json.dumps({"date": "2026-12-02", "failed": []}), encoding="utf-8")
        return 0

    work = tmp_path / "out" / "demo-public"
    res = demo.run_demo(work, config=tmp_path / "config", runner=runner, today="2026-12-02")
    assert [a for a, _ in calls] == [["weekly"]]
    assert all(c == work for _, c in calls)
    held = (work / "config" / "holdings.local.toml").read_text(encoding="utf-8")
    assert "PRIVATE" not in held and "never copied" not in held and "ROUTA" in held
    assert (work / "config" / "watchlist.toml").exists()
    assert res["failed"] == [] and res["site"] == work / "out" / "site"


def test_run_demo_reports_failed_steps(tmp_path):
    (tmp_path / "config").mkdir()

    def runner(args, cwd):
        (Path(cwd) / "out").mkdir(exist_ok=True)
        (Path(cwd) / "out" / "refreshed.json").write_text(json.dumps({"date": "2026-12-02", "failed": ["ideas"]}), encoding="utf-8")
        return 0

    res = demo.run_demo(tmp_path / "w", config=tmp_path / "config", runner=runner, today="2026-12-02")
    assert res["failed"] == ["ideas"]


def test_run_demo_removes_a_stale_private_copy_first(tmp_path):
    (tmp_path / "config").mkdir()
    work = tmp_path / "w"
    (work / "config").mkdir(parents=True)
    (work / demo.MARKER).write_text("", encoding="utf-8")
    (work / "config" / "interests.local.toml").write_text("old = 1\n", encoding="utf-8")
    demo.run_demo(work, config=tmp_path / "config", runner=lambda a, c: 0, today="2026-12-02")
    assert not (work / "config" / "interests.local.toml").exists()


@pytest.mark.parametrize("bad", [".", "config", "data", "out"])
def test_run_demo_refuses_folders_that_hold_real_files(tmp_path, monkeypatch, bad):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config").mkdir()
    with pytest.raises(ValueError):
        demo.run_demo(Path(bad), config=tmp_path / "config", runner=lambda a, c: 0, today="2026-12-02")


def test_run_demo_refuses_a_folder_it_did_not_make(tmp_path):
    (tmp_path / "config").mkdir()
    work = tmp_path / "mine"
    work.mkdir()
    (work / "notes.txt").write_text("keep", encoding="utf-8")
    with pytest.raises(ValueError):
        demo.run_demo(work, config=tmp_path / "config", runner=lambda a, c: 0, today="2026-12-02")
    assert (work / "notes.txt").exists()


def test_universe_files_load_and_only_name_invented_companies(tmp_path):
    from nordic_desk import demofeed
    from nordic_desk.config import load_ideas, load_instruments, load_tech, load_watchlist
    demo.write_universe(tmp_path)
    wl, inst = load_watchlist(tmp_path / "watchlist.toml"), load_instruments(tmp_path / "instruments.toml")
    assert set(wl) <= set(demofeed.UNIVERSE) and set(load_tech(tmp_path / "watchlist.toml")) <= set(wl)
    assert {i.ticker for i in inst.values()} <= set(demofeed.UNIVERSE)
    assert all(t in demofeed.UNIVERSE for ts in load_ideas(tmp_path / "ideas.toml").values() for t in ts)
    held = {t for _, t, _, _ in demo.POSITIONS}
    assert held <= set(demofeed.UNIVERSE)
