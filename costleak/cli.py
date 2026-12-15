import argparse
from pathlib import Path
from costleak.version import VERSION


def main():
    parser = argparse.ArgumentParser(prog="costleak")
    parser.add_argument(
        "--version", action="version", version=VERSION
    )

    commands = parser.add_subparsers(
        dest="command", required=True
    )

    launch = commands.add_parser(
        "launch", help="Start local dashboard"
    )

    launch.add_argument("--no-browser", action="store_true")
    launch.add_argument("--port", type=int, default=8000)
    launch.add_argument("--root", type=Path)

    args = parser.parse_args()

    from costleak.enterprise.local_welcome import launch as launch_local

    launch_local(
        no_browser=args.no_browser,
        port=args.port,
        root=args.root,
    )


if __name__ == "__main__":
    main()
