"""Make the README screenshots from the offline demo (no account, no network).

    python scripts/screenshots.py            # writes docs/*.svg
"""

import asyncio
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("APPDATA", str(ROOT / ".shots-config"))  # never touch the real config

import app as app_mod  # noqa: E402
import demo  # noqa: E402

app_mod._PREFS_FILE = ROOT / ".shots-config" / "prefs.json"
OUT = ROOT / "docs"
SHOTS = [
    ("hero", "tokyo-night"),
    ("theme-catppuccin-mocha", "catppuccin-mocha"),
    ("theme-nord", "nord"),
    ("theme-gruvbox", "gruvbox"),
    ("theme-rose-pine-dawn", "rose-pine-dawn"),
]


async def shot(name: str, theme: str) -> None:
    a = app_mod.SpotifyApp(demo.DemoSpotify(), "demo-device", "Demo device", theme=theme)
    async with a.run_test(size=(120, 34)) as pilot:
        await pilot.pause(0.5)
        lv = a.query_one("#playlist-list")
        lv.index = 1
        await pilot.press("enter")
        await pilot.pause(0.6)
        await pilot.press("down", "down", "down", "enter")
        await pilot.pause(0.6)
        a.save_screenshot(filename=f"{name}.svg", path=str(OUT))
    print("wrote", OUT / f"{name}.svg")


def main() -> None:
    OUT.mkdir(exist_ok=True)
    (ROOT / ".shots-config").mkdir(exist_ok=True)
    for name, theme in SHOTS:
        asyncio.run(shot(name, theme))


if __name__ == "__main__":
    main()
