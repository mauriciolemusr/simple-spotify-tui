"""Local end-to-end check of the exit guard on Windows (NOT run in CI: it needs a real desktop window).

    python scripts/check_exit_guard.py

Starts a stand-in Spotify.exe (a copy of ping.exe) and a stand-in spotifytui in its own console window with the
guard, then (1) hard-kills the app and (2) clicks X on its window. Each time the stand-in Spotify.exe must end.
Do not run it while the real Spotify plays: the guard quits every Spotify.exe.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import launcher  # noqa: E402

NO_WINDOW, NEW_CONSOLE = 0x08000000, 0x00000010
CLOSE_WINDOW = ("import ctypes, sys\nk32, u32 = ctypes.windll.kernel32, ctypes.windll.user32\nk32.FreeConsole()\n"
                "assert k32.AttachConsole(int(sys.argv[1]))\nu32.PostMessageW(k32.GetConsoleWindow(), 0x0010, 0, 0)\n")


def fake_spotify(tmp: Path) -> subprocess.Popen:
    exe = tmp / "Spotify.exe"
    shutil.copy(Path(os.environ["SystemRoot"]) / "System32" / "PING.EXE", exe)
    p = subprocess.Popen([str(exe), "-n", "300", "127.0.0.1"], stdout=subprocess.DEVNULL, creationflags=NO_WINDOW)
    time.sleep(1)
    return p


def app(flags: int) -> subprocess.Popen:
    code = f"import sys; sys.path.insert(0, {str(ROOT)!r}); import launcher, time; launcher.start_guard(); time.sleep(300)"
    return subprocess.Popen([sys.executable, "-c", code], creationflags=flags)


def gone(seconds: float) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if not launcher.spotify_running():
            return True
        time.sleep(0.05)
    return False


def case(name: str, flags: int, end_app) -> bool:
    with tempfile.TemporaryDirectory() as d:
        sp, a = fake_spotify(Path(d)), app(flags)
        try:
            time.sleep(3)
            t0 = time.monotonic()
            end_app(a)
            ok = gone(15)
            print(f"{'PASS' if ok else 'FAIL'}  {name}  (Spotify gone {time.monotonic() - t0:.1f} s after the app ended)")
            return ok
        finally:
            for p in (a, sp):
                if p.poll() is None:
                    p.kill()


def main() -> int:
    if sys.platform != "win32":
        print("Windows only.")
        return 0
    if launcher.spotify_running():
        print("Spotify is running. Quit it first: this check ends every Spotify.exe.")
        return 2
    r1 = case("hard kill of spotifytui", NO_WINDOW, lambda a: a.kill())
    r2 = case("click X on the terminal window", NEW_CONSOLE,
              lambda a: subprocess.run([sys.executable, "-c", CLOSE_WINDOW, str(a.pid)], timeout=30,
                                       creationflags=NO_WINDOW))
    return 0 if r1 and r2 else 1


if __name__ == "__main__":
    raise SystemExit(main())
