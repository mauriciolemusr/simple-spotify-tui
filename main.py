"""CLI entry point for spotify-tui (command: spotifytui; spotify-tui also works)."""

import argparse
import getpass
import sys

import launcher


def _version() -> str:
    try:
        from importlib.metadata import version
        return version("spotify-tui")
    except Exception:  # running from a source checkout
        return "dev"


def setup():
    """Interactive first-time configuration wizard."""
    config_dir = launcher.config_dir()
    env_file = config_dir / ".env"

    print()
    print("  spotify-tui setup")
    print("  ─────────────────")
    print()
    print("  You'll need a Spotify app to use this.")
    print("  Create one at: https://developer.spotify.com/dashboard")
    print("  Set the redirect URI to: http://127.0.0.1:8888/callback")
    print()

    client_id = input("  Client ID: ").strip()
    if not client_id:
        print("  Client ID is required.")
        sys.exit(1)

    client_secret = getpass.getpass("  Client Secret (hidden while you type): ").strip()
    if not client_secret:
        print("  Client Secret is required.")
        sys.exit(1)

    config_dir.mkdir(parents=True, exist_ok=True)
    env_file.write_text(
        f"SPOTIPY_CLIENT_ID={client_id}\n"
        f"SPOTIPY_CLIENT_SECRET={client_secret}\n"
        f"SPOTIPY_REDIRECT_URI=http://127.0.0.1:8888/callback\n"
    )
    print()
    print(f"  Config saved to {env_file}")
    print()

    # Load env BEFORE importing spotify (which runs load_dotenv at module level)
    print("  Opening browser for Spotify authorization...")
    from dotenv import load_dotenv
    load_dotenv(env_file, override=True)
    import spotify
    spotify.get_spotify()

    print()
    print("  Setup complete! Run `spotifytui` to start.")
    print()


def cli():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        prog="spotifytui",
        description="Terminal UI for Spotify",
    )
    parser.add_argument("--no-launch", action="store_true",
                        help="do not start the Spotify desktop app; use a device that already runs")
    parser.add_argument("--visible", action="store_true",
                        help="start the Spotify desktop app minimized, but do not hide its window")
    parser.add_argument("--keep-spotify", action="store_true",
                        help="leave the Spotify desktop app running when you quit")
    parser.add_argument("--theme", metavar="NAME",
                        help="use this theme for this run (see `spotifytui themes`); your saved theme is kept")
    parser.add_argument("--demo", action="store_true",
                        help="try the interface with sample data: no Spotify account, no network")
    parser.add_argument("--version", action="version", version=f"%(prog)s {_version()}")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("setup", help="Run the setup wizard")
    sub.add_parser("show", help="Bring back the hidden Spotify desktop window")
    sub.add_parser("themes", help="List the themes")
    sub.add_parser("where", help="Show where the config, token cache and settings are stored")
    args = parser.parse_args()

    if args.command == "setup":
        setup()
        return
    if args.command == "show":
        launcher.show_spotify_windows()
        return
    if args.command == "where":
        d = launcher.config_dir()
        print(f"config folder : {d}")
        print(f"credentials   : {d / '.env'}  (exists: {(d / '.env').exists()})")
        print(f"login token   : {d / '.cache'}  (exists: {(d / '.cache').exists()})")
        print(f"settings      : {d / 'prefs.json'}  (exists: {(d / 'prefs.json').exists()})")
        return
    if args.command == "themes":
        from app import SpotifyApp, _load_prefs
        saved = _load_prefs().get("theme")
        for name in sorted(SpotifyApp.theme_names()):
            print(f"{'*' if name == saved else ' '} {name}")
        return

    if args.demo:
        import demo
        from app import SpotifyApp
        SpotifyApp(demo.DemoSpotify(), demo.DemoSpotify.DEVICE["id"], "Demo device", theme=args.theme).run()
        return

    # Check if config exists, auto-run setup if missing
    env_file = launcher.config_dir() / ".env"
    if not env_file.exists():
        print("  No config found. Running first-time setup...\n")
        setup()

    import spotify
    from app import SpotifyApp

    sp = spotify.get_spotify()
    device_id, device_name = spotify.pick_device(sp, launch=not args.no_launch, background=not args.visible)
    quit_on_exit = spotify.PLAYS_ON_THIS_COMPUTER and not args.keep_spotify
    # The guard covers the exits where no code of ours runs: the terminal window closed, a kill, a crash.
    guard = launcher.start_guard() if quit_on_exit else None
    try:
        SpotifyApp(sp, device_id, device_name, theme=args.theme).run()
    finally:  # q, Ctrl+C or an error: pause first, then quit (nicer than the guard's plain quit)
        if quit_on_exit:
            quit_desktop_app(sp, device_id)
        launcher.stop_guard(guard)


def quit_desktop_app(sp, device_id: str) -> None:
    """Stop the music, then quit the Spotify desktop app of this computer."""
    try:
        sp.pause_playback(device_id=device_id)
    except Exception:
        pass  # already paused, or offline: quit anyway
    if not launcher.quit_spotify():
        print("  Could not quit the Spotify app. Close it from the tray.")


if __name__ == "__main__":
    cli()
