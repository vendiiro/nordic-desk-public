from nordic_desk import launcher


def test_opens_when_the_server_is_already_running():
    calls = []
    launcher.open_desk(8765, up=lambda p: True, is_desk=lambda p: True, start=lambda p: calls.append("start"), launch=lambda u: calls.append(u), wait=lambda p: True)
    assert calls == ["http://127.0.0.1:8765/index.html"]


def test_starts_the_server_first_when_it_is_down():
    calls = []
    launcher.open_desk(8765, up=lambda p: False, is_desk=lambda p: False, start=lambda p: calls.append(("start", p)), launch=lambda u: calls.append(u), wait=lambda p: True)
    assert calls == [("start", 8765), "http://127.0.0.1:8765/index.html"]


def test_gives_up_when_the_server_never_comes_up():
    calls = []
    try:
        launcher.open_desk(8765, up=lambda p: False, is_desk=lambda p: False, start=lambda p: None, launch=lambda u: calls.append(u), wait=lambda p: False)
    except RuntimeError as e:
        assert "did not start" in str(e)
    else:
        raise AssertionError("expected RuntimeError")
    assert calls == []


def test_app_window_command_prefers_edge_or_chrome():
    cmd = launcher.app_command("http://x/", find=lambda names: "/usr/bin/chromium" if "chromium" in names else None)
    assert cmd == ["/usr/bin/chromium", "--app=http://x/"]
    assert launcher.app_command("http://x/", find=lambda names: None) is None


def test_another_app_on_the_port_is_never_opened_instead_of_nordic_desk():
    calls = []
    # something else (another local app) answers on 8765; Nordic Desk is not running anywhere
    url = launcher.open_desk(8765, up=lambda p: p == 8765, is_desk=lambda p: False, start=lambda p: calls.append(("start", p)),
                             launch=lambda u: calls.append(u), wait=lambda p: True)
    assert url == "http://127.0.0.1:8766/index.html" and calls == [("start", 8766), url]


def test_reuses_a_nordic_desk_server_on_a_later_port():
    calls = []
    url = launcher.open_desk(8765, up=lambda p: p in (8765, 8766), is_desk=lambda p: p == 8766, start=lambda p: calls.append("start"),
                             launch=lambda u: calls.append(u), wait=lambda p: True)
    assert url == "http://127.0.0.1:8766/index.html" and calls == [url]


def test_is_desk_recognises_the_manifest_and_nothing_else():
    import io
    ok = lambda body: (lambda url, timeout=1: io.BytesIO(body))
    assert launcher.is_desk(1, fetch=ok(b'{"name": "Nordic Desk"}')) is True
    assert launcher.is_desk(1, fetch=ok(b'{"name": "Market Leaderboard"}')) is False
    assert launcher.is_desk(1, fetch=ok(b"<html>not json")) is False

    def boom(url, timeout=1):
        raise OSError("refused")
    assert launcher.is_desk(1, fetch=boom) is False
