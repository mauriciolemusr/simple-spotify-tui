"""Quitting spotifytui also quits the Spotify desktop app of this computer (but never a phone or other device)."""

import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402

import launcher  # noqa: E402
import main  # noqa: E402
import spotify  # noqa: E402


class FakeSp:
    def __init__(self, fail=False):
        self.paused = []
        self.fail = fail

    def pause_playback(self, device_id=None):
        if self.fail:
            raise RuntimeError("offline")
        self.paused.append(device_id)


def run_cli(monkeypatch, argv, on_this_computer, app_raises=None):
    """Run main.cli() with every outside part faked. Returns (quit calls, fake client)."""
    calls = []
    sp = FakeSp()
    monkeypatch.setattr(sys, "argv", ["spotifytui", *argv])
    monkeypatch.setattr(launcher, "config_dir", lambda: _Cfg())
    monkeypatch.setattr(spotify, "get_spotify", lambda: sp)

    def pick(_sp, launch=True, background=True):
        spotify.PLAYS_ON_THIS_COMPUTER = on_this_computer
        return "dev1", "Device"

    monkeypatch.setattr(spotify, "pick_device", pick)
    monkeypatch.setattr(launcher, "quit_spotify", lambda: calls.append("quit") or True)

    class FakeApp:
        def __init__(self, *a, **k):
            pass

        def run(self):
            if app_raises:
                raise app_raises

    import app
    monkeypatch.setattr(app, "SpotifyApp", FakeApp)
    monkeypatch.setattr(spotify, "PLAYS_ON_THIS_COMPUTER", False)
    if app_raises:
        with pytest.raises(type(app_raises)):
            main.cli()
    else:
        main.cli()
    return calls, sp


class _Cfg:
    def __truediv__(self, other):
        return self

    def exists(self):
        return True


def test_quit_pauses_then_quits_the_app_on_this_computer(monkeypatch):
    calls, sp = run_cli(monkeypatch, [], on_this_computer=True)
    assert sp.paused == ["dev1"]
    assert calls == ["quit"]


def test_other_device_is_never_touched(monkeypatch):
    calls, sp = run_cli(monkeypatch, [], on_this_computer=False)
    assert calls == [] and sp.paused == []


def test_keep_spotify_flag_leaves_it_running(monkeypatch):
    calls, sp = run_cli(monkeypatch, ["--keep-spotify"], on_this_computer=True)
    assert calls == [] and sp.paused == []


def test_ctrl_c_or_crash_still_quits(monkeypatch):
    calls, _ = run_cli(monkeypatch, [], on_this_computer=True, app_raises=KeyboardInterrupt())
    assert calls == ["quit"]


def test_pause_failure_does_not_stop_the_quit(monkeypatch):
    calls = []
    monkeypatch.setattr(launcher, "quit_spotify", lambda: calls.append("quit") or True)
    main.quit_desktop_app(FakeSp(fail=True), "dev1")
    assert calls == ["quit"]


def test_pick_device_marks_this_computer(monkeypatch):
    class Sp:
        def devices(self):
            return {"devices": [{"id": "c", "name": "HOST", "type": "Computer", "is_active": True}]}

    monkeypatch.setattr(launcher, "this_computer", lambda: "host")
    monkeypatch.setattr(spotify, "PLAYS_ON_THIS_COMPUTER", False)
    spotify.pick_device(Sp())
    assert spotify.PLAYS_ON_THIS_COMPUTER is True


def test_pick_device_does_not_mark_a_phone(monkeypatch):
    class Sp:
        def devices(self):
            return {"devices": [{"id": "p", "name": "iPhone", "type": "Smartphone", "is_active": True}]}

    monkeypatch.setattr(launcher, "this_computer", lambda: "host")
    monkeypatch.setattr(launcher, "spotify_running", lambda: True)  # no launch attempt
    monkeypatch.setattr(spotify, "PLAYS_ON_THIS_COMPUTER", False)
    spotify.pick_device(Sp())
    assert spotify.PLAYS_ON_THIS_COMPUTER is False


@pytest.mark.skipif(sys.platform != "win32", reason="real process test for Windows")
def test_windows_quit_ends_a_real_spotify_exe(tmp_path):
    """A stand-in process named Spotify.exe (a copy of ping.exe) is ended for real."""
    fake = tmp_path / "Spotify.exe"
    shutil.copy(os.path.join(os.environ["SystemRoot"], "System32", "PING.EXE"), fake)
    p = subprocess.Popen([str(fake), "-n", "120", "127.0.0.1"], stdout=subprocess.DEVNULL,
                         creationflags=0x08000000)
    try:
        for _ in range(40):
            if launcher.spotify_running():
                break
            time.sleep(0.1)
        assert launcher.spotify_running()
        t0 = time.monotonic()
        assert launcher.quit_spotify(timeout=2) is True
        assert time.monotonic() - t0 < 15
        assert p.wait(timeout=5) is not None
        assert not launcher.spotify_running()
    finally:
        if p.poll() is None:
            p.kill()
