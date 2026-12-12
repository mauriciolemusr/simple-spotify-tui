"""Offline demo: a fake Spotify client with sample data.

Used by `spotifytui --demo` (try the UI with no Spotify account), the screenshot script and the tests.
Nothing here talks to the network.
"""

from __future__ import annotations

import time

_ARTISTS = [
    ("Midnight Static", "Neon Harbor"), ("Low Tide", "Glass Animals Club"), ("Paper Planes", "The Quiet Hours"),
    ("Slow Burn", "Aurora Fields"), ("Cassette Summer", "Velvet Arcade"), ("Northbound", "Pine & Ember"),
    ("Afterglow", "Lumen"), ("City Lights", "Neon Harbor"), ("Drift", "Coastal Drive"), ("Gold Hour", "Aurora Fields"),
    ("Analog Dreams", "Velvet Arcade"), ("Satellite", "The Quiet Hours"), ("Wildfire", "Pine & Ember"),
    ("Echoes", "Lumen"), ("Night Swim", "Coastal Drive"), ("Static Bloom", "Glass Animals Club"),
    ("Tunnel Vision", "Neon Harbor"), ("Open Road", "Coastal Drive"), ("Moonrise", "Aurora Fields"),
    ("Polaroid", "Velvet Arcade"), ("Undertow", "Low Season"), ("Halcyon", "Lumen"), ("Kites", "The Quiet Hours"),
    ("Firefly", "Pine & Ember"),
]

_PLAYLISTS = [
    ("Late Night Coding", 48), ("Focus Flow", 112), ("Road Trip", 64), ("Lo-fi Mornings", 87), ("Gym", 35),
    ("Chill Sunday", 52), ("Discover Weekly", 30), ("Indie Gems", 140),
]


def _track(i: int) -> dict:
    name, artist = _ARTISTS[i % len(_ARTISTS)]
    return {
        "id": f"demo{i:04d}",
        "uri": f"spotify:track:demo{i:04d}",
        "name": name,
        "artists": [{"name": artist}],
        "duration_ms": 150_000 + (i * 7919) % 120_000,
    }


def _page(items: list, offset: int, limit: int, total: int, kind: str) -> dict:
    nxt = offset + limit
    return {"items": items, "total": total, "offset": offset, "limit": limit,
            "next": f"demo:{kind}:{nxt}" if nxt < total else None}


class DemoSpotify:
    """The subset of spotipy.Spotify that spotify-tui uses, backed by sample data."""

    DEVICE = {"id": "demo-device", "name": "Demo device", "type": "Computer", "is_active": True, "volume_percent": 60}

    def __init__(self, liked: int = 124):
        self._liked_total = liked
        self._liked = {f"demo{i:04d}" for i in range(liked)}
        self._playing = True
        self._index = 3
        self._progress = 83_000
        self._started = time.monotonic()
        self._volume = 60
        self._shuffle = False
        self._repeat = "off"

    # ── library ──
    def current_user_playlists(self, limit: int = 50, offset: int = 0):
        items = [{"name": n, "id": f"pl{i}", "tracks": {"total": t}} for i, (n, t) in enumerate(_PLAYLISTS)]
        return _page(items[offset:offset + limit], offset, limit, len(items), "playlists")

    def playlist_tracks(self, playlist_id: str, limit: int = 50, offset: int = 0):
        total = dict((f"pl{i}", t) for i, (_, t) in enumerate(_PLAYLISTS)).get(playlist_id, 20)
        seed = int(playlist_id[2:] or 0) * 5
        items = [{"track": _track(seed + i)} for i in range(offset, min(offset + limit, total))]
        return _page(items, offset, limit, total, f"pl:{playlist_id}")

    def current_user_saved_tracks(self, limit: int = 50, offset: int = 0):
        items = [{"track": _track(i)} for i in range(offset, min(offset + limit, self._liked_total))]
        return _page(items, offset, limit, self._liked_total, "liked")

    def next(self, result: dict):
        _, kind, *rest = result["next"].split(":")
        offset = int(rest[-1])
        if kind == "playlists":
            return self.current_user_playlists(offset=offset)
        if kind == "liked":
            return self.current_user_saved_tracks(offset=offset)
        return self.playlist_tracks(rest[0], offset=offset)

    def search(self, q: str, type: str = "track", limit: int = 25):
        q = q.lower()
        hits = [_track(i) for i in range(len(_ARTISTS))
                if q in _ARTISTS[i][0].lower() or q in _ARTISTS[i][1].lower()]
        return {"tracks": {"items": hits[:limit]}}

    # ── playback ──
    def devices(self):
        return {"devices": [dict(self.DEVICE, volume_percent=self._volume)]}

    def current_playback(self):
        if self._playing:
            self._progress += int((time.monotonic() - self._started) * 1000)
        self._started = time.monotonic()
        t = _track(self._index)
        self._progress = min(self._progress, t["duration_ms"])
        return {"item": t, "progress_ms": self._progress, "is_playing": self._playing,
                "device": dict(self.DEVICE, volume_percent=self._volume),
                "shuffle_state": self._shuffle, "repeat_state": self._repeat}

    def start_playback(self, device_id=None, context_uri=None, uris=None, offset=None):
        if uris and offset and "position" in offset:
            self._index = int(uris[offset["position"]].rsplit("demo", 1)[1])
            self._progress = 0
        elif offset and "uri" in offset:
            self._index = int(offset["uri"].rsplit("demo", 1)[1])
            self._progress = 0
        self._playing = True
        self._started = time.monotonic()

    def pause_playback(self, device_id=None):
        self.current_playback()
        self._playing = False

    def next_track(self, device_id=None):
        self._index, self._progress = self._index + 1, 0

    def previous_track(self, device_id=None):
        self._index, self._progress = max(0, self._index - 1), 0

    def volume(self, volume_percent: int, device_id=None):
        self._volume = volume_percent

    def shuffle(self, state: bool, device_id=None):
        self._shuffle = state

    def repeat(self, state: str, device_id=None):
        self._repeat = state

    def current_user_saved_tracks_contains(self, tracks):
        return [t in self._liked for t in tracks]

    def current_user_saved_tracks_add(self, tracks):
        self._liked.update(tracks)

    def current_user_saved_tracks_delete(self, tracks):
        self._liked.difference_update(tracks)
