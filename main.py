from __future__ import annotations

import argparse
import socket
from pathlib import Path

from data.seed_sample_db import seed_database


def main() -> None:
    root = Path(__file__).resolve().parent
    for name in ["workspace", "uploads", "logs", "data"]:
        (root / name).mkdir(parents=True, exist_ok=True)
    parser = argparse.ArgumentParser(description="Mini Agent")
    subparsers = parser.add_subparsers(dest="command")

    cli_parser = subparsers.add_parser("cli", help="Run single command or enter interactive mode")
    cli_parser.add_argument("text", nargs="?")
    cli_parser.add_argument("--interactive", action="store_true")
    cli_parser.add_argument("--provider")
    cli_parser.add_argument("--image", action="append", default=[])

    webui_parser = subparsers.add_parser("webui", help="Start WebUI")
    webui_parser.add_argument("--provider")

    subparsers.add_parser("setup", help="Initialize sample data")

    args = parser.parse_args()
    command = args.command or "webui"

    if command == "setup":
        seed_database(root / "data" / "sample.db")
        print("Sample database ready: data/sample.db")
        return
    if command == "cli":
        from adapters.cli import run_cli, run_interactive

        if args.interactive:
            try:
                run_interactive(root, provider=args.provider)
            except Exception as exc:  # noqa: BLE001
                print(f"CLI error: {exc}")
            return
        if not args.text:
            parser.error("cli mode needs text or --interactive")
        maybe_seed(root)
        try:
            print(run_cli(root, args.text, provider=args.provider, image_paths=args.image))
        except Exception as exc:  # noqa: BLE001
            print(f"CLI error: {exc}")
        return
    if command == "webui":
        import uvicorn

        from adapters.server import create_app
        from core import load_config

        maybe_seed(root)
        config = load_config(root)
        host = config.get("webui", {}).get("host", "127.0.0.1")
        base_port = int(config.get("webui", {}).get("port", 8000))
        port = pick_available_port(host, base_port)
        print(f"WebUI running at http://{host}:{port}")
        uvicorn.run(create_app(root), host=host, port=port)


def maybe_seed(root: Path) -> None:
    db_path = root / "data" / "sample.db"
    if not db_path.exists():
        seed_database(db_path)


def pick_available_port(host: str, start_port: int, max_tries: int = 20) -> int:
    for port in range(start_port, start_port + max_tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind((host, port))
                return port
            except OSError:
                continue
    raise RuntimeError(f"No available port found between {start_port} and {start_port + max_tries - 1}")


if __name__ == "__main__":
    main()
