"""`nordic-desk open`: open the home page in its own app window, starting the local server first if it is not running."""
from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import time
import webbrowser

HOST = "127.0.0.1"
BROWSERS = ("msedge", "microsoft-edge", "chrome", "google-chrome", "chromium", "chromium-browser")
WIN_PATHS = (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
             r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe")


def is_up(port: int, timeout: float = 0.4) -> bool:
    try:
        with socket.create_connection((HOST, port), timeout=timeout):
            return True
    except OSError:
        return False


def is_desk(port: int, fetch=None) -> bool:
    """True when what answers on the port is Nordic Desk (its manifest says so), not another local app."""
    import json
    import urllib.request
    fetch = fetch or urllib.request.urlopen
    try:
        with fetch(f"http://{HOST}:{port}/manifest.webmanifest", timeout=1) as r:
            return json.loads(r.read().decode("utf-8")).get("name") == "Nordic Desk"
    except Exception:  # noqa: BLE001  not up, not JSON, not ours: all mean "not Nordic Desk"
        return False


def pick_port(port: int, up, is_desk_fn, tries: int = 20) -> tuple[int, bool]:
    """The first port from `port` that already serves Nordic Desk (True) or is free for a new server (False).
    A port held by another app is skipped, never opened."""
    for p in range(port, port + tries):
        if is_desk_fn(p):
            return p, True
        if not up(p):
            return p, False
    raise RuntimeError(f"No free port from {port} to {port + tries - 1}. Run nordic-desk serve --port <free port>.")


def wait_up(port: int, seconds: float = 15) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if is_up(port):
            return True
        time.sleep(0.25)
    return False


def start_server(port: int) -> None:
    """Run `nordic-desk serve` detached, so closing the app window or the terminal leaves it running."""
    kw: dict = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if os.name == "nt":
        kw["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
    else:
        kw["start_new_session"] = True
    subprocess.Popen([sys.executable, "-c", "from nordic_desk.build import main; main()", "serve", "--port", str(port)], **kw)


def _find(names) -> str | None:
    for n in names:
        if (p := shutil.which(n)):
            return p
    return next((p for p in WIN_PATHS if os.path.exists(p)), None)


def app_command(url: str, find=_find) -> list[str] | None:
    exe = find(BROWSERS)
    return [exe, f"--app={url}"] if exe else None


def launch_app(url: str) -> None:
    cmd = app_command(url)
    if cmd:
        subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        webbrowser.open(url)  # no Edge or Chrome found: an ordinary tab still works


def open_desk(port: int = 8765, *, up=is_up, is_desk=is_desk, start=start_server, launch=launch_app, wait=wait_up) -> str:
    port, running = pick_port(port, up, is_desk)
    url = f"http://{HOST}:{port}/index.html"
    if not running:
        start(port)
        if not wait(port):
            raise RuntimeError(f"The server did not start on port {port}. Run nordic-desk serve to see why.")
    launch(url)
    return url
