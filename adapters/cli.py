from __future__ import annotations

from pathlib import Path

from core import build_agent, setup_logging
from safety import (
    is_dangerous_request,
    is_delete_request,
    reset_request_policy,
    set_request_policy,
)


def run_cli(
    root: Path,
    text: str,
    provider: str | None = None,
    image_paths: list[str] | None = None,
) -> str:
    # Block clearly dangerous system-level operations
    if is_dangerous_request(text):
        return "Request rejected: dangerous operation detected."

    delete_confirmed = False

    # Require explicit user confirmation for delete operations
    if is_delete_request(text):
        answer = input(
            "Delete operation detected. Do you confirm deletion? (y/N): "
        ).strip().lower()

        if answer not in {"y", "yes"}:
            return "Deletion cancelled by user."

        delete_confirmed = True

    agent, _ = build_agent(root, provider)
    logger = setup_logging(root)
    logger.info("CLI request received")

    token = set_request_policy(delete_confirmed)

    try:
        return agent.run(text, image_paths=image_paths or [])
    finally:
        reset_request_policy(token)


def run_interactive(root: Path, provider: str | None = None) -> None:
    print("Mini Agent interactive mode. Type 'exit' or 'quit' to stop.")

    while True:
        text = input("You> ").strip()

        if text.lower() in {"exit", "quit"}:
            break

        reply = run_cli(root, text, provider=provider)
        print(f"Agent> {reply}")