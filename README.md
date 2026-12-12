# spotify-tui

A terminal UI for controlling Spotify.

![screenshot](screenshot.png)

## Install

```
pipx install git+https://github.com/mauriciolemusr/simple-spotify-tui.git
```

Or with pip:

```
pip install git+https://github.com/mauriciolemusr/simple-spotify-tui.git
```

On Windows, `uv tool install git+https://github.com/mauriciolemusr/simple-spotify-tui.git` also works.

## Usage

```
spotifytui
```

On first run you'll be walked through creating a Spotify app and authorizing access.

If this computer has no Spotify device online, `spotifytui` starts the Spotify desktop app in the background
(minimized, and on Windows its window is hidden once it is online), then plays through it.

| Option / command     | What it does                                              |
|----------------------|-----------------------------------------------------------|
| `--no-launch`        | Do not start the desktop app; use a device that runs     |
| `--visible`          | Start the desktop app minimized, but keep its window     |
| `spotifytui show`    | Bring back the hidden Spotify window (Windows)            |
| `spotifytui setup`   | Run the setup wizard again                                |

Config lives in `%APPDATA%\spotify-tui` on Windows and `~/.config/spotify-tui` elsewhere.

## Keybindings

| Key       | Action      |
|-----------|-------------|
| Space     | Play/Pause  |
| n         | Next track  |
| p         | Prev track  |
| + / -     | Volume      |
| l         | Like/unlike |
| s         | Shuffle     |
| r         | Repeat      |
| /         | Search      |
| t         | Cycle theme |
| Tab       | Switch focus|
| Esc       | Back        |
| q         | Quit        |

## Prerequisites

- Spotify Premium account
- Python 3.11+
- Windows, Linux or macOS
- For the auto start: the Spotify desktop app, logged in once
- A Spotify Connect device running somewhere (desktop app, phone, web player, spotifyd, etc.)

## License

MIT

Built by Mauricio and Claude ❤️
