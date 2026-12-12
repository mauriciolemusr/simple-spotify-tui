"""The exit guard quits Spotify when spotifytui ends WITHOUT running its own exit code
(terminal window closed, hard kill). Real processes; Windows uses a stand-in named Spotify.exe."""

import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402

import launcher  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="real process test for Windows")


def _fake_spotify(tmp_path):
    fake = tmp_path / "Spotify.exe"
    shutil.copy(os.path.join(os.environ["SystemRoot"], "System32", "PING.EXE"), fake)
    p = subprocess.Popen([str(fake), "-n", "300", "127.0.0.1"], stdout=subprocess.DEVNULL, creationflags=0x08000000)
    for _ in range(50):
        if launcher.spotify_running():
            return p
        time.sleep(0.1)
    raise AssertionError("stand-in Spotify.exe did not start")


def _stub_app(flags):
    """A stand-in for spotifytui: starts the guard for itself, then idles."""
    code = f"import sys; sys.path.insert(0, {ROOT!r}); import launcher, time; launcher.start_guard(); time.sleep(300)"
    return subprocess.Popen([sys.executable, "-c", code], creationflags=flags)


def _gone_within(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if not launcher.spotify_running():
            return True
        time.sleep(0.25)
    return False


def test_hard_kill_of_the_app_quits_spotify(tmp_path):
    sp = _fake_spotify(tmp_path)
    app = _stub_app(0x08000000)
    try:
        time.sleep(2)  # guard is up
        assert launcher.spotify_running()
        app.kill()  # TerminateProcess: no exit code of the app runs
        assert _gone_within(15)
    finally:
        for p in (app, sp):
            if p.poll() is None:
                p.kill()


_CLOSE_WINDOW = (
    "import ctypes, sys\n"
    "k32, u32 = ctypes.windll.kernel32, ctypes.windll.user32\n"
    "k32.FreeConsole()\n"
    "assert k32.AttachConsole(int(sys.argv[1]))\n"
    "u32.PostMessageW(k32.GetConsoleWindow(), 0x0010, 0, 0)\n"  # WM_CLOSE = the user clicks X on the window
)


def test_closing_the_terminal_window_quits_spotify(tmp_path):
    """Click X on the app's console window. Windows then ends the app with no exit code run
    (STATUS_CONTROL_C_EXIT); before this fix Spotify kept playing."""
    sp = _fake_spotify(tmp_path)
    app = _stub_app(0x00000010)  # CREATE_NEW_CONSOLE: the app has its own window, like a terminal
    try:
        time.sleep(3)  # guard is up
        subprocess.run([sys.executable, "-c", _CLOSE_WINDOW, str(app.pid)], timeout=30, creationflags=0x08000000)
        try:
            app.wait(timeout=15)  # the window close ended the app
        except subprocess.TimeoutExpired:
            # CI runners (GitHub windows-latest) run as a service with no interactive desktop: the close request
            # never reaches a real window there. The guard itself is proven by the hard-kill test.
            pytest.skip("no interactive console window on this machine (service desktop)")
        assert _gone_within(15)
    finally:
        for p in (app, sp):
            if p.poll() is None:
                p.kill()


def test_clean_quit_stops_the_guard_and_leaves_spotify_to_main(tmp_path):
    sp = _fake_spotify(tmp_path)
    try:
        guard = launcher.start_guard(pid=os.getpid())
        assert guard is not None
        time.sleep(1)
        assert guard.poll() is None
        launcher.stop_guard(guard)
        guard.wait(timeout=5)
        time.sleep(1)
        assert launcher.spotify_running()  # the stopped guard did not touch Spotify
    finally:
        if sp.poll() is None:
            sp.kill()
