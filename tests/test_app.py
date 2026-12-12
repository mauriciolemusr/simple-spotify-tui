"""Drive the real Textual app headless with the offline demo client (no network, no Spotify account)."""

import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest  # noqa: E402

import app as app_mod  # noqa: E402
import demo  # noqa: E402


@pytest.fixture
def prefs_file(tmp_path, monkeypatch):
    p = tmp_path / "prefs.json"
    monkeypatch.setattr(app_mod, "_PREFS_FILE", p)
    return p


def make_app(theme=None):
    return app_mod.SpotifyApp(demo.DemoSpotify(), "demo-device", "Demo device", theme=theme)


def run(coro):
    return asyncio.run(coro)


def test_theme_key_saves_and_next_start_restores(prefs_file):
    async def first():
        a = make_app()
        async with a.run_test() as pilot:
            await pilot.pause()
            await pilot.press("t")
            await pilot.pause()
            return a.theme

    chosen = run(first())
    assert json.loads(prefs_file.read_text())["theme"] == chosen

    async def second():
        a = make_app()
        async with a.run_test() as pilot:
            await pilot.pause()
            return a.theme

    assert run(second()) == chosen


def test_theme_set_any_other_way_is_saved_too(prefs_file):
    """The Ctrl+P theme picker sets App.theme directly; that must persist as well."""
    async def go():
        a = make_app()
        async with a.run_test() as pilot:
            await pilot.pause()
            a.theme = "nord"
            await pilot.pause()

    run(go())
    assert json.loads(prefs_file.read_text())["theme"] == "nord"


def test_start_does_not_overwrite_saved_theme(prefs_file):
    prefs_file.write_text(json.dumps({"theme": "dracula", "other": 1}))

    async def go():
        a = make_app()
        async with a.run_test() as pilot:
            await pilot.pause()
            return a.theme

    assert run(go()) == "dracula"
    assert json.loads(prefs_file.read_text()) == {"theme": "dracula", "other": 1}


def test_theme_flag_is_for_one_run_only(prefs_file):
    prefs_file.write_text(json.dumps({"theme": "dracula"}))

    async def go():
        a = make_app(theme="nord")
        async with a.run_test() as pilot:
            await pilot.pause()
            return a.theme

    assert run(go()) == "nord"
    assert json.loads(prefs_file.read_text())["theme"] == "dracula"


def test_unknown_or_broken_prefs_fall_back_quietly(prefs_file):
    prefs_file.write_text("{not json")

    async def go():
        a = make_app()
        async with a.run_test() as pilot:
            await pilot.pause()
            return a.theme

    assert run(go()) in app_mod.SpotifyApp.theme_names() + ["textual-dark"]


def test_late_tick_while_closing_does_not_crash(prefs_file):
    """A timer tick or worker callback can arrive after the widgets are gone (app closing)."""
    async def go():
        a = make_app()
        async with a.run_test() as pilot:
            await pilot.pause()
            a._current = {"name": "Song", "artist": "Artist"}
            a._is_playing, a._duration_ms = True, 60_000
            await a.query_one("#now-playing").remove()
            a._tick()                  # must not raise NoMatches
            a._render_now_playing()

    run(go())


def test_demo_loads_playlists_and_plays_a_track(prefs_file):
    async def go():
        a = make_app()
        async with a.run_test(size=(140, 40)) as pilot:
            await pilot.pause(0.5)
            lv = a.query_one("#playlist-list")
            n_playlists = len(lv.children)
            lv.index = 0
            await pilot.press("enter")
            await pilot.pause(0.5)
            n_tracks = len(a._tracks)
            await pilot.press("down", "enter")
            await pilot.pause(0.5)
            return n_playlists, n_tracks, a._current.get("name"), a._is_playing

    n_playlists, n_tracks, now, playing = run(go())
    assert n_playlists == 1 + len(demo._PLAYLISTS)
    assert n_tracks == 124
    assert now and playing
