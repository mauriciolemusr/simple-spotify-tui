"""CLI entry point for spotify-tui (command: spotifytui; spotify-tui also works)."""

import argparse
import sys

import launcher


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

    client_secret = input("  Client Secret: ").strip()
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
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("setup", help="Run the setup wizard")
    sub.add_parser("show", help="Bring back the hidden Spotify desktop window")
    args = parser.parse_args()

    if args.command == "setup":
        setup()
        return
    if args.command == "show":
        launcher.show_spotify_windows()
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
    SpotifyApp(sp, device_id, device_name).run()


if __name__ == "__main__":
    cli()
