"""Device pick and background launch, with a fake Spotify client and a fake launcher (no network, no app start)."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import launcher  # noqa: E402
import spotify  # noqa: E402


class FakeSp:
    def __init__(self, rounds):
        self.rounds = list(rounds)

    def devices(self):
        return {"devices": self.rounds.pop(0) if len(self.rounds) > 1 else self.rounds[0]}


def comp(i, name, active=False):
    return {"id": i, "name": name, "type": "Computer", "is_active": active}


def phone(i, active=False):
    return {"id": i, "name": "iPhone", "type": "Smartphone", "is_active": active}


def setup(monkeypatch, running=False, starts=True):
    calls = {"start": 0, "hide": 0}
    monkeypatch.setattr(launcher, "this_computer", lambda: "MAURICIO-PC")
    monkeypatch.setattr(launcher, "spotify_running", lambda: running)
    monkeypatch.setattr(launcher, "start_spotify", lambda: calls.__setitem__("start", calls["start"] + 1) or starts)
    monkeypatch.setattr(launcher, "hide_spotify_windows", lambda timeout=0: calls.__setitem__("hide", 1) or 1)
    monkeypatch.setattr(spotify.time, "sleep", lambda s: None)
    return calls


def test_own_computer_already_online_no_launch(monkeypatch):
    calls = setup(monkeypatch)
    sp = FakeSp([[phone("p"), comp("c", "mauricio-pc")]])
    assert spotify.pick_device(sp) == ("c", "mauricio-pc")
    assert calls["start"] == 0


def test_starts_app_hidden_and_uses_new_device(monkeypatch):
    calls = setup(monkeypatch)
    sp = FakeSp([[phone("p")], [phone("p")], [phone("p"), comp("new", "Spotify on Windows")]])
    assert spotify.pick_device(sp) == ("new", "Spotify on Windows")
    assert calls == {"start": 1, "hide": 1}


def test_visible_flag_does_not_hide(monkeypatch):
    calls = setup(monkeypatch)
    sp = FakeSp([[], [comp("c", "MAURICIO-PC")]])
    assert spotify.pick_device(sp, background=False)[0] == "c"
    assert calls == {"start": 1, "hide": 0}


def test_no_launch_uses_the_active_device(monkeypatch):
    calls = setup(monkeypatch)
    sp = FakeSp([[phone("p", active=True), comp("x", "Other PC")]])
    assert spotify.pick_device(sp, launch=False) == ("p", "iPhone")
    assert calls["start"] == 0


def test_app_not_online_in_time_never_hides_a_login_window(monkeypatch):
    calls = setup(monkeypatch)
    sp = FakeSp([[phone("p")]])
    assert spotify.pick_device(sp) == ("p", "iPhone")
    assert calls == {"start": 1, "hide": 0}


def test_linux_finds_native_then_flatpak(monkeypatch):
    import subprocess
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(launcher.shutil, "which", lambda n: "/usr/bin/spotify" if n == "spotify" else None)
    assert launcher.find_spotify() == ["/usr/bin/spotify", "--minimized"]
    monkeypatch.setattr(launcher.shutil, "which", lambda n: "/usr/bin/flatpak" if n == "flatpak" else None)
    monkeypatch.setattr(launcher.subprocess, "run",
                        lambda *a, **k: subprocess.CompletedProcess(a, 0))
    assert launcher.find_spotify() == ["/usr/bin/flatpak", "run", "com.spotify.Client", "--minimized"]
    monkeypatch.setattr(launcher.subprocess, "run",
                        lambda *a, **k: subprocess.CompletedProcess(a, 1))
    assert launcher.find_spotify() is None


def test_config_dir_windows_uses_appdata_unless_old_config_exists(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    monkeypatch.setattr(launcher.Path, "home", lambda: tmp_path / "home")
    assert launcher.config_dir() == tmp_path / "roaming" / "spotify-tui"
    old = tmp_path / "home" / ".config" / "spotify-tui"
    old.mkdir(parents=True)
    (old / ".env").write_text("x")
    assert launcher.config_dir() == old
