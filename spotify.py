"""Spotify API layer — thin wrappers around spotipy for the TUI."""

import time

import launcher

CONFIG_DIR = launcher.config_dir()
CONFIG_DIR.mkdir(parents=True, exist_ok=True)

from dotenv import load_dotenv

load_dotenv(CONFIG_DIR / ".env")

import requests.adapters
import spotipy
from spotipy.oauth2 import CacheFileHandler, SpotifyOAuth
from urllib3.util.retry import Retry

SCOPE = (
    "user-read-playback-state "
    "user-modify-playback-state "
    "user-read-currently-playing "
    "playlist-read-private "
    "playlist-read-collaborative "
    "user-library-read "
    "user-library-modify"
)


def get_spotify() -> spotipy.Spotify:
    cache_handler = CacheFileHandler(cache_path=str(CONFIG_DIR / ".cache"))
    auth = SpotifyOAuth(scope=SCOPE, open_browser=True, cache_handler=cache_handler)
    sp = spotipy.Spotify(auth_manager=auth, retries=0)
    no_retry = Retry(total=0, status_forcelist=[])
    adapter = requests.adapters.HTTPAdapter(max_retries=no_retry)
    sp._session.mount("https://", adapter)
    sp._session.mount("http://", adapter)
    return sp


def _devices(sp: spotipy.Spotify) -> list[dict]:
    try:
        return sp.devices().get("devices", [])
    except Exception:
        return []


def _this_computer(devices: list[dict], before: set | None = None) -> dict | None:
    """The Connect device of this computer: a Computer device named like this host.

    `before`: device ids seen before we started the app; a single NEW Computer device is then ours too
    (the desktop app may use a display name that differs from the host name)."""
    host = launcher.this_computer().lower()
    computers = [d for d in devices if d.get("type") == "Computer"]
    for d in computers:
        if d.get("name", "").lower() == host:
            return d
    if before is not None:
        new = [d for d in computers if d.get("id") not in before]
        if len(new) == 1:
            return new[0]
    return None


# Set by pick_device: True when playback runs on the Spotify desktop app of THIS computer
# (then spotifytui quits that app when it exits).
PLAYS_ON_THIS_COMPUTER = False


def pick_device(sp: spotipy.Spotify, launch: bool = True, background: bool = True) -> tuple[str, str]:
    """Find a Spotify Connect device. Returns (device_id, device_name).

    If this computer has no device yet and `launch` is on, start the Spotify desktop app minimized (and hide its
    window when `background` is on), then wait for its device. This computer's device is chosen without a prompt.
    """
    devices = _devices(sp)
    mine = _this_computer(devices)

    if not mine and launch and not launcher.spotify_running():
        before = {d.get("id") for d in devices}
        if launcher.start_spotify():
            print("  Starting Spotify in the background...")
            for attempt in range(20):  # the app needs a few seconds to log in and show up as a device
                time.sleep(1.5)
                devices = _devices(sp)
                mine = _this_computer(devices, before)
                if mine:
                    break
            # Hide the window only once the app is logged in and online: a login window must stay visible.
            if mine and background:
                launcher.hide_spotify_windows(timeout=5)
            elif not mine:
                print("  Spotify started but is not online yet. If it shows a login window, log in once.")
        else:
            print("  Spotify desktop app not found; looking for other devices.")

    if mine:
        global PLAYS_ON_THIS_COMPUTER
        PLAYS_ON_THIS_COMPUTER = True
        print(f"Using device: {mine['name']}")
        return mine["id"], mine["name"]

    for attempt in range(6):
        if devices:
            break
        print(f"  Waiting for devices... ({attempt + 1}/5)")
        time.sleep(2)
        devices = _devices(sp)

    if not devices:
        print("ERROR: No Spotify Connect devices found.")
        print("Install the Spotify desktop app, or open Spotify on a phone or the web player, then try again.")
        raise SystemExit(1)

    active = [d for d in devices if d.get("is_active")]
    if len(active) == 1 and len(devices) > 1:
        d = active[0]
        print(f"Using active device: {d['name']}")
        return d["id"], d["name"]

    if len(devices) == 1:
        d = devices[0]
        print(f"Using device: {d['name']}")
        return d["id"], d["name"]

    print("\nAvailable devices:")
    for i, d in enumerate(devices, 1):
        active = " (active)" if d.get("is_active") else ""
        print(f"  {i}. {d['name']} — {d['type']}{active}")

    while True:
        try:
            choice = input(f"\nSelect device [1-{len(devices)}]: ").strip()
            idx = int(choice) - 1
            if 0 <= idx < len(devices):
                d = devices[idx]
                return d["id"], d["name"]
        except (ValueError, EOFError):
            pass
        print(f"Please enter a number between 1 and {len(devices)}")


def api_call(fn, *args, max_retries: int = 4, **kwargs):
    """Call a Spotify API function with rate-limit retry loop."""
    for attempt in range(max_retries + 1):
        try:
            return fn(*args, **kwargs)
        except spotipy.SpotifyException as e:
            if e.http_status == 429 and attempt < max_retries:
                wait = int(e.headers.get("Retry-After", 5)) if e.headers else 5
                time.sleep(wait)
                continue
            raise


def parse_tracks(items: list, wrapper_key: str | None = "track") -> list[dict]:
    tracks = []
    for item in items:
        t = item.get(wrapper_key) if wrapper_key else item
        if not t:
            continue
        artists = ", ".join(a["name"] for a in t.get("artists", []))
        tracks.append({
            "name": t.get("name", "Unknown"),
            "artist": artists,
            "uri": t.get("uri", ""),
            "id": t.get("id", ""),
            "duration_ms": t.get("duration_ms", 0),
        })
    return tracks


def fmt_time(ms: int) -> str:
    s = ms // 1000
    return f"{s // 60}:{s % 60:02d}"


# ── Convenience wrappers (blocking, called from Textual workers) ─────


def fetch_playlists(sp: spotipy.Spotify) -> list[dict]:
    results = api_call(sp.current_user_playlists, limit=50)
    all_pl = list(results.get("items", []))
    while results.get("next"):
        results = api_call(sp.next, results)
        if results:
            all_pl.extend(results.get("items", []))
    return [
        {
            "name": pl["name"],
            "id": pl["id"],
            "total": pl.get("tracks", {}).get("total", 0),
        }
        for pl in all_pl
    ]


def fetch_playlist_tracks(
    sp: spotipy.Spotify, playlist_id: str, on_page=None,
) -> list[dict]:
    first_page = api_call(sp.playlist_tracks, playlist_id, limit=50)
    return _stream_pages(sp, first_page, "track", on_page)


def fetch_liked_tracks(sp: spotipy.Spotify, on_page=None) -> list[dict]:
    first_page = api_call(sp.current_user_saved_tracks, limit=50)
    return _stream_pages(sp, first_page, "track", on_page)


def _stream_pages(sp, first_page, wrapper_key, on_page=None) -> list[dict]:
    """Paginate and optionally call on_page(batch) after each page."""
    all_tracks = []
    batch = parse_tracks(first_page.get("items", []), wrapper_key=wrapper_key)
    all_tracks.extend(batch)
    if on_page and batch:
        on_page(batch)
    results = first_page
    while results.get("next"):
        results = api_call(sp.next, results)
        if results:
            batch = parse_tracks(results.get("items", []), wrapper_key=wrapper_key)
            all_tracks.extend(batch)
            if on_page and batch:
                on_page(batch)
    return all_tracks


def search_tracks(sp: spotipy.Spotify, query: str, limit: int = 25) -> list[dict]:
    results = api_call(sp.search, q=query, type="track", limit=limit)
    items = results.get("tracks", {}).get("items", [])
    return parse_tracks(items, wrapper_key=None)


def fetch_playback(sp: spotipy.Spotify) -> dict | None:
    try:
        pb = api_call(sp.current_playback)
        if pb and pb.get("item"):
            return pb
    except Exception:
        pass
    return None
