"""Quitting spotifytui also quits the Spotify desktop app of this computer (but never a phone or other device)."""

import os
import sys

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


def _fake_os(monkeypatch, platform, running):
    """Fake the process list: `running` is the list of answers spotify_running() gives, in order."""
    cmds = []
    answers = list(running)
    monkeypatch.setattr(sys, "platform", platform)
    monkeypatch.setattr(launcher, "spotify_running", lambda: answers.pop(0) if len(answers) > 1 else answers[0])
    monkeypatch.setattr(launcher.subprocess, "run", lambda cmd, **k: cmds.append(cmd))
    monkeypatch.setattr(launcher.shutil, "which", lambda n: None)
    monkeypatch.setattr(launcher.time, "sleep", lambda s: None)
    return cmds


def test_quit_not_running_does_nothing(monkeypatch):
    cmds = _fake_os(monkeypatch, "win32", [False])
    assert launcher.quit_spotify() is True
    assert cmds == []


def test_quit_windows_polite_close_is_enough(monkeypatch):
    cmds = _fake_os(monkeypatch, "win32", [True, False])
    assert launcher.quit_spotify(timeout=1) is True
    assert cmds == [["taskkill", "/IM", "Spotify.exe", "/T"]]


def test_quit_windows_forces_when_it_stays_in_the_tray(monkeypatch):
    t = iter(range(0, 10_000))
    monkeypatch.setattr(launcher.time, "monotonic", lambda: next(t))
    cmds = _fake_os(monkeypatch, "win32", [True] * 5 + [False])
    launcher.quit_spotify(timeout=2)
    assert cmds == [["taskkill", "/IM", "Spotify.exe", "/T"], ["taskkill", "/IM", "Spotify.exe", "/T", "/F"]]


def test_quit_macos_asks_the_app_to_quit(monkeypatch):
    cmds = _fake_os(monkeypatch, "darwin", [True, False])
    assert launcher.quit_spotify(timeout=1) is True
    assert cmds == [["osascript", "-e", 'quit app "Spotify"']]


def test_quit_linux_uses_pkill(monkeypatch):
    cmds = _fake_os(monkeypatch, "linux", [True, False])
    assert launcher.quit_spotify(timeout=1) is True
    assert cmds == [["pkill", "-x", "spotify"]]
