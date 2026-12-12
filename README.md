<div align="center">

# spotifytui

**A fast, keyboard-driven Spotify player for your terminal.**

No feeds, no banners, no mouse. Just your music.

[![CI](https://github.com/mauriciolemusr/simple-spotify-tui/actions/workflows/ci.yml/badge.svg)](https://github.com/mauriciolemusr/simple-spotify-tui/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![Platforms](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

![spotifytui](docs/hero.svg)

</div>

## Why

The Spotify app is built to keep you browsing. `spotifytui` is built to get out of the way:

- **Quiet.** Your playlists, your liked songs, search and a now-playing bar. Nothing else on screen.
- **Hidden.** It starts the Spotify app for you in the background and hides its window.
- **Private.** It talks only to Spotify, through a Spotify app *you* own. No servers in between, no analytics,
  no tracking. Your keys and your login token stay on your computer.
- **Fast.** Every action is one key. Big libraries load page by page, so you can play at once.
- **Yours.** 20 color themes. Pick one, and it is there the next time you open it.

## Features

- Browse all your playlists and Liked Songs, and play any track
- Search the full Spotify catalog
- Play, pause, next, previous, volume, shuffle, repeat
- Like and unlike the current track
- Live now-playing bar: progress, volume, shuffle and repeat state
- 20 themes, saved between runs
- Starts the Spotify app in the background (hidden on Windows, minimized on macOS and Linux)
- Reconnects when the playback device drops
- A demo mode to try it without an account

## Install

You need **Python 3.11+** and **Spotify Premium** (Spotify allows playback control only for Premium accounts).

```bash
# recommended: installs the spotifytui command in its own environment
uv tool install git+https://github.com/mauriciolemusr/simple-spotify-tui.git

# or with pipx
pipx install git+https://github.com/mauriciolemusr/simple-spotify-tui.git
```

Want a look first? Try it with sample data. No account needed:

```bash
uvx --from git+https://github.com/mauriciolemusr/simple-spotify-tui.git spotifytui --demo
```

## Setup (one time, about 3 minutes)

`spotifytui` uses your own free Spotify developer app. That is what keeps it private: no one else's server
holds your login.

1. Go to the [Spotify Developer Dashboard](https://developer.spotify.com/dashboard) and log in.
2. Click **Create app**. Any name and description work.
3. Under **Redirect URIs**, add exactly:
   ```
   http://127.0.0.1:8888/callback
   ```
4. Under **Which API/SDKs are you planning to use?**, check **Web API**. Save.
5. Open the app's **Settings**. Copy the **Client ID**. Click **View client secret** and copy it too.
6. Run `spotifytui`. Paste the Client ID and the Client Secret when asked (the secret stays hidden while you type).
7. Your browser opens. Click **Agree**.

Done. From now on, just type:

```bash
spotifytui
```

> Your own Spotify account works right away. To let someone else use *your* app, add their email under
> **User Management** in the dashboard, or let them create their own app.

## Keybindings

| Key           | Action                                 |
|---------------|----------------------------------------|
| `Space`       | Play / pause                           |
| `n` / `p`     | Next / previous track                  |
| `+` / `-`     | Volume up / down                       |
| `l`           | Like / unlike the current track        |
| `s`           | Shuffle on / off                       |
| `r`           | Repeat: off → all → one                |
| `/`           | Search                                 |
| `Enter`       | Open a playlist / play a track         |
| `↑` / `↓`     | Move                                   |
| `Tab`         | Switch between playlists and tracks    |
| `Esc`         | Close search / back                    |
| `t`           | Next theme                             |
| `Ctrl+P`      | Command palette (pick a theme by name) |
| `q`           | Quit                                   |

## Themes

Press `t` to cycle, or `Ctrl+P` → *Change theme* to pick one by name. Your choice is saved for the next start.

```bash
spotifytui themes            # list the themes (* marks your saved one)
spotifytui --theme nord      # try a theme for one run; your saved theme stays
```

| Catppuccin Mocha | Nord |
|---|---|
| ![catppuccin-mocha](docs/theme-catppuccin-mocha.svg) | ![nord](docs/theme-nord.svg) |
| **Gruvbox** | **Rosé Pine Dawn** |
| ![gruvbox](docs/theme-gruvbox.svg) | ![rose-pine-dawn](docs/theme-rose-pine-dawn.svg) |

All themes: atom-one-dark, atom-one-light, catppuccin-frappe, catppuccin-latte, catppuccin-macchiato,
catppuccin-mocha, dracula, flexoki, gruvbox, monokai, nord, rose-pine, rose-pine-dawn, rose-pine-moon,
solarized-dark, solarized-light, textual-dark, textual-light, tokyo-night, ansi-dark, ansi-light.

## Playing in the background

When this computer has no Spotify device online, `spotifytui` starts the Spotify desktop app for you:

| OS      | What happens                                                         |
|---------|----------------------------------------------------------------------|
| Windows | Spotify starts minimized, and its window is hidden once it is online |
| macOS   | Spotify starts in the background and does not take focus             |
| Linux   | Spotify starts minimized                                             |

If Spotify asks you to log in, its window stays visible so you can do that once.

When you quit `spotifytui` (`q`, Ctrl+C, or by closing the terminal window), it quits the Spotify app on this
computer too. It never closes Spotify on your phone or another device. Use `--keep-spotify` to leave it running.

Prefer another device (phone, speaker, `spotifyd`)? Start it first, then run `spotifytui --no-launch`.

## Commands and options

| Command                  | What it does                                                   |
|--------------------------|----------------------------------------------------------------|
| `spotifytui`             | Start the player                                               |
| `spotifytui --demo`      | Try the interface with sample data (no account, no network)    |
| `spotifytui --theme X`   | Use theme X for this run only                                  |
| `spotifytui --no-launch` | Do not start the Spotify app; use a device that is already on  |
| `spotifytui --visible`   | Start the Spotify app minimized, but do not hide it            |
| `spotifytui --keep-spotify` | Leave the Spotify app running when you quit                 |
| `spotifytui themes`      | List the themes                                                |
| `spotifytui show`        | Bring back the hidden Spotify window (Windows)                 |
| `spotifytui setup`       | Run the setup again (new Client ID or secret)                  |
| `spotifytui where`       | Show where your settings are stored                            |
| `spotifytui --version`   | Show the version                                               |

`spotify-tui` also works as a name for the same command.

## Your data

Everything stays in one folder on your computer:

| OS            | Folder                  |
|---------------|-------------------------|
| Windows       | `%APPDATA%\spotify-tui` |
| macOS / Linux | `~/.config/spotify-tui` |

| File         | What it holds                                |
|--------------|----------------------------------------------|
| `.env`       | Your Client ID and Client Secret             |
| `.cache`     | Your Spotify login token (renewed for you)   |
| `prefs.json` | Your settings (theme)                        |

To sign out, delete `.cache`. To remove everything, delete the folder. Never share or commit these files.

## Troubleshooting

| Problem | Fix |
|---|---|
| `INVALID_CLIENT: Invalid redirect URI` in the browser | The redirect URI in the dashboard must be exactly `http://127.0.0.1:8888/callback` |
| "No Spotify Connect devices found" | Install the Spotify desktop app, or open Spotify on any device, then run again |
| "Spotify Premium required for this action" | Playback control needs Premium (a Spotify rule) |
| Wrong keys, or a new app | `spotifytui setup` |
| You want to see the hidden Spotify window | `spotifytui show` |

## Development

```bash
git clone https://github.com/mauriciolemusr/simple-spotify-tui.git
cd simple-spotify-tui
uv venv && uv pip install -e . pytest
uv run pytest                          # UI tests run headless with demo data
uv run python scripts/screenshots.py   # rebuild the images in docs/
```

CI runs the tests on Windows, macOS and Linux.

## License

[MIT](LICENSE) © Mauricio Lemus

Not affiliated with or endorsed by Spotify. Spotify is a trademark of Spotify AB.
