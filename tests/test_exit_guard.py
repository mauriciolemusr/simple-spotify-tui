"""Exit guard: unit tests only (no real processes). The real end-to-end check is scripts/check_exit_guard.py."""

import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import launcher  # noqa: E402


class FakePopen:
    calls = []

    def __init__(self, cmd, **kw):
        FakePopen.calls.append((cmd, kw))
        self.killed = False
        self.done = False

    def poll(self):
        return 0 if self.done else None

    def kill(self):
        self.killed = True


def test_guard_waits_for_the_app_then_quits_spotify(monkeypatch):
    order = []
    monkeypatch.setattr(launcher, "_wait_for_exit", lambda pid: order.append(("wait", pid)))
    monkeypatch.setattr(launcher, "quit_spotify", lambda timeout=5.0: order.append(("quit",)) or True)
    launcher._guard_main(4242)
    assert order == [("wait", 4242), ("quit",)]


def test_start_guard_runs_launcher_guard_for_this_pid(monkeypatch):
    FakePopen.calls = []
    monkeypatch.setattr(launcher.subprocess, "Popen", FakePopen)
    g = launcher.start_guard(pid=777)
    cmd, kw = FakePopen.calls[0]
    assert g is not None
    assert cmd[0] == sys.executable and cmd[1].endswith("launcher.py") and cmd[2:] == ["guard", "777"]
    assert kw["stdin"] is subprocess.DEVNULL and kw["stdout"] is subprocess.DEVNULL


def test_start_guard_windows_is_hidden_and_outside_the_terminal(monkeypatch):
    FakePopen.calls = []
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(launcher.subprocess, "Popen", FakePopen)
    launcher.start_guard(pid=1)
    flags = FakePopen.calls[0][1]["creationflags"]
    assert flags & 0x08000000  # CREATE_NO_WINDOW: no window, own console
    assert flags & 0x00000200  # CREATE_NEW_PROCESS_GROUP
    assert not flags & 0x00000008  # never DETACHED_PROCESS


def test_start_guard_unix_has_its_own_session(monkeypatch):
    FakePopen.calls = []
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(launcher.subprocess, "Popen", FakePopen)
    launcher.start_guard(pid=1)
    assert FakePopen.calls[0][1]["start_new_session"] is True  # survives the terminal's SIGHUP


def test_start_guard_failure_returns_none(monkeypatch):
    def boom(*a, **k):
        raise OSError("no")
    monkeypatch.setattr(launcher.subprocess, "Popen", boom)
    assert launcher.start_guard(pid=1) is None


def test_stop_guard_kills_a_running_guard_and_ignores_the_rest():
    g = FakePopen(["x"])
    launcher.stop_guard(g)
    assert g.killed
    done = FakePopen(["x"])
    done.done = True
    launcher.stop_guard(done)
    assert not done.killed
    launcher.stop_guard(None)  # no error


def test_wait_for_exit_returns_when_the_pid_is_gone(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    seen = []

    def kill(pid, sig):
        seen.append(pid)
        if len(seen) >= 2:
            raise ProcessLookupError
    monkeypatch.setattr(launcher.os, "kill", kill)
    monkeypatch.setattr(launcher.time, "sleep", lambda s: None)
    launcher._wait_for_exit(99)
    assert seen == [99, 99]
