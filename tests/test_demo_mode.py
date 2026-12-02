from nordic_desk.views import demomode

PAGE = ('<!doctype html><html><head><link rel="manifest" href="/manifest.webmanifest"></head><body>\n'
        '<nav><a href="desk.html">Desk</a><a href="import.html">Import</a></nav>'
        "<script>if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});</script>"
        '<script>fetch("/api/card?t=X")</script></body></html>')


def test_demoize_adds_banner_and_shim_before_page_scripts():
    out = demomode.demoize(PAGE)
    assert out.index('class="demo-banner"') < out.index("<nav>")
    assert "invented portfolio" in out and "Not investment advice" in out
    assert out.index("window.fetch") < out.index('fetch("/api/card')  # the shim runs first


def test_demoize_removes_manifest_service_worker_and_import_link():
    out = demomode.demoize(PAGE)
    assert "manifest.webmanifest" not in out and "serviceWorker" not in out
    assert "import.html" not in out and "Desk</a>" in out


def test_demoize_is_idempotent():
    once = demomode.demoize(PAGE)
    assert demomode.demoize(once) == once


def test_apply_rewrites_every_page_and_drops_server_only_files(tmp_path):
    (tmp_path / "analysis").mkdir()
    for p in ("index.html", "analysis/AAPL.html", "import.html"):
        (tmp_path / p).write_text(PAGE, encoding="utf-8")
    for p in ("sw.js", "manifest.webmanifest", "icon-192.png"):
        (tmp_path / p).write_text("x", encoding="utf-8")
    demomode.apply(tmp_path)
    assert "demo-banner" in (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "demo-banner" in (tmp_path / "analysis" / "AAPL.html").read_text(encoding="utf-8")
    assert sorted(p.name for p in tmp_path.rglob("*") if p.is_file()) == ["AAPL.html", "index.html"]


def test_active_reads_the_marker_file(tmp_path):
    from nordic_desk.demo import MARKER
    assert not demomode.active(tmp_path)
    (tmp_path / MARKER).write_text("", encoding="utf-8")
    assert demomode.active(tmp_path)


def test_sources_say_simulated_not_yahoo_or_nordnet():
    page = "<body><p>Prices from Yahoo Finance; holdings from the Nordnet report of 2 Dec.</p><p>Or browse Yahoo lists</p></body>"
    out = demomode.demoize(page)
    assert "Yahoo" not in out and "Nordnet" not in out and "simulated data" in out
