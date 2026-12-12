"""Platform helpers: the config folder, and starting the Spotify desktop app in the background."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

# Windows process flags. Never DETACHED_PROCESS: a console-less parent makes console children open windows.
_CREATE_NEW_PROCESS_GROUP = 0x00000200
_CREATE_BREAKAWAY_FROM_JOB = 0x01000000
_SW_HIDE = 0
_SW_SHOWMINNOACTIVE = 7


def config_dir() -> Path:
    """%APPDATA%\\spotify-tui on Windows, ~/.config/spotify-tui elsewhere."""
    old = Path.home() / ".config" / "spotify-tui"
    if sys.platform == "win32" and os.environ.get("APPDATA") and not (old / ".env").exists():
        return Path(os.environ["APPDATA"]) / "spotify-tui"
    return old


def find_spotify() -> list[str] | None:
    """The command that starts the Spotify desktop app minimized, or None when it is not installed."""
    if sys.platform == "win32":
        candidates = [
            Path(os.environ.get("APPDATA", "")) / "Spotify" / "Spotify.exe",                         # spotify.com installer
            Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WindowsApps" / "Spotify.exe",  # Microsoft Store alias
        ]
        for exe in candidates:
            if exe.is_file():
                return [str(exe), "--minimized"]
        return None
    if sys.platform == "darwin":
        if Path("/Applications/Spotify.app").exists() or (Path.home() / "Applications" / "Spotify.app").exists():
            return ["open", "-g", "-a", "Spotify"]  # -g: do not bring it to the front
        return None
    exe = shutil.which("spotify")  # distro package, snap (/snap/bin) or the .deb from spotify.com
    if exe:
        return [exe, "--minimized"]
    flatpak = shutil.which("flatpak")
    if flatpak and subprocess.run([flatpak, "info", "com.spotify.Client"], capture_output=True,
                                  timeout=10).returncode == 0:
        return [flatpak, "run", "com.spotify.Client", "--minimized"]
    return None


def spotify_running() -> bool:
    """True when a Spotify desktop process runs for this user."""
    try:
        if sys.platform == "win32":
            out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Spotify.exe", "/NH"], capture_output=True,
                                 text=True, timeout=10, creationflags=0x08000000).stdout
            return "spotify.exe" in out.lower()
        return subprocess.run(["pgrep", "-x", "spotify" if sys.platform != "darwin" else "Spotify"],
                              capture_output=True, timeout=10).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def quit_spotify(timeout: float = 1.0) -> bool:
    """Quit the Spotify desktop app on this computer. Asks it to close first, then forces it.

    `timeout`: how long the close request gets before the forced end. Short on purpose: Spotify often only
    hides in the tray on a close request, so a long wait just keeps the music playing.

    Returns True when no Spotify process runs afterwards. Never raises.
    """
    if not spotify_running():
        return True
    try:
        if sys.platform == "win32":
            nw = 0x08000000  # CREATE_NO_WINDOW
            subprocess.run(["taskkill", "/IM", "Spotify.exe", "/T"], capture_output=True, timeout=10, creationflags=nw)
            if _wait_gone(timeout):
                return True
            # Spotify may only minimize to the tray on a close request: end it for real.
            subprocess.run(["taskkill", "/IM", "Spotify.exe", "/T", "/F"], capture_output=True, timeout=10,
                           creationflags=nw)
        elif sys.platform == "darwin":
            subprocess.run(["osascript", "-e", 'quit app "Spotify"'], capture_output=True, timeout=10)
            if _wait_gone(timeout):
                return True
            subprocess.run(["pkill", "-9", "-x", "Spotify"], capture_output=True, timeout=10)
        else:
            flatpak = shutil.which("flatpak")
            if flatpak:
                subprocess.run([flatpak, "kill", "com.spotify.Client"], capture_output=True, timeout=10)
            subprocess.run(["pkill", "-x", "spotify"], capture_output=True, timeout=10)
            if _wait_gone(timeout):
                return True
            subprocess.run(["pkill", "-9", "-x", "spotify"], capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        pass
    return _wait_gone(timeout)


def _wait_gone(timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not spotify_running():
            return True
        time.sleep(0.1)
    return not spotify_running()


def start_spotify() -> bool:
    """Start the Spotify desktop app minimized, without a console window. Returns True when a start was made."""
    cmd = find_spotify()
    if not cmd:
        return False
    try:
        if sys.platform == "win32":
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = _SW_SHOWMINNOACTIVE
            try:
                subprocess.Popen(cmd, startupinfo=si, close_fds=True,
                                 creationflags=_CREATE_NEW_PROCESS_GROUP | _CREATE_BREAKAWAY_FROM_JOB)
            except OSError:  # the job of the terminal may refuse a breakaway
                subprocess.Popen(cmd, startupinfo=si, close_fds=True, creationflags=_CREATE_NEW_PROCESS_GROUP)
        else:
            subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
        return True
    except OSError:
        return False


def hide_spotify_windows(timeout: float = 15.0) -> int:
    """Windows only: hide every top-level Spotify window (the app keeps playing). Returns the number hidden."""
    if sys.platform != "win32":
        return 0
    import ctypes
    from ctypes import wintypes

    user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
    hidden = 0
    deadline = time.monotonic() + timeout

    def is_spotify(hwnd) -> bool:
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        h = kernel32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        try:
            buf = ctypes.create_unicode_buffer(520)
            size = wintypes.DWORD(len(buf))
            if not kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                return False
            return buf.value.lower().endswith("\\spotify.exe")
        finally:
            kernel32.CloseHandle(h)

    proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    while time.monotonic() < deadline:
        found = []

        def cb(hwnd, _):
            if user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) > 0 and is_spotify(hwnd):
                found.append(hwnd)
            return True

        user32.EnumWindows(proc(cb), 0)
        for hwnd in found:
            user32.ShowWindow(hwnd, _SW_HIDE)
            hidden += 1
        if hidden:
            return hidden
        time.sleep(0.5)
    return hidden


def show_spotify_windows() -> None:
    """Windows only: bring back hidden Spotify windows (spotifytui show)."""
    if sys.platform != "win32":
        return
    exe = find_spotify()
    if exe:  # starting Spotify.exe again while it runs brings its window back
        subprocess.Popen([exe[0]], close_fds=True, creationflags=_CREATE_NEW_PROCESS_GROUP)


def this_computer() -> str:
    """The name Spotify Connect gives this computer (the host name)."""
    return platform.node()


# ── Exit guard ──────────────────────────────────────────────────────
# A clean quit (q, Ctrl+C) runs main's own exit code. Closing the terminal window, a Task Manager kill or a
# crash of the terminal ends spotifytui with no chance to run any code. So a tiny hidden guard process waits for
# spotifytui to end, however it ends, and then quits the Spotify app.


def start_guard(pid: int | None = None) -> subprocess.Popen | None:
    """Start the hidden guard for process `pid` (default: this process). Returns the guard, or None."""
    cmd = [sys.executable, os.path.abspath(__file__), "guard", str(pid or os.getpid())]
    try:
        if sys.platform == "win32":
            nw = 0x08000000  # CREATE_NO_WINDOW: own hidden console, so closing the terminal does not reach it
            try:
                return subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL, close_fds=True,
                                        creationflags=nw | _CREATE_NEW_PROCESS_GROUP | _CREATE_BREAKAWAY_FROM_JOB)
            except OSError:  # the job of the terminal may refuse a breakaway
                return subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL, close_fds=True,
                                        creationflags=nw | _CREATE_NEW_PROCESS_GROUP)
        return subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                close_fds=True, start_new_session=True)  # own session: survives the terminal's SIGHUP
    except OSError:
        return None


def stop_guard(guard: subprocess.Popen | None) -> None:
    """End the guard after a clean quit (main already quit Spotify itself)."""
    if guard and guard.poll() is None:
        try:
            guard.kill()
        except OSError:
            pass


def _wait_for_exit(pid: int) -> None:
    """Block until process `pid` has ended."""
    if sys.platform == "win32":
        import ctypes
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
        if not h:
            return  # already gone
        try:
            k32.WaitForSingleObject(h, 0xFFFFFFFF)  # INFINITE
        finally:
            k32.CloseHandle(h)
        return
    while True:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return
        except PermissionError:
            pass
        time.sleep(0.5)


def _guard_main(pid: int) -> None:
    _wait_for_exit(pid)
    quit_spotify()


if __name__ == "__main__" and len(sys.argv) == 3 and sys.argv[1] == "guard":
    _guard_main(int(sys.argv[2]))
