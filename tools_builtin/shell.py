from __future__ import annotations

import subprocess
from pathlib import Path

from safety import delete_is_confirmed, is_dangerous_command, is_delete_command


BASH_SCHEMA = {
    "type": "object",
    "properties": {
        "command": {"type": "string"},
        "timeout": {"type": "integer", "default": 60, "description": "Seconds"},
    },
    "required": ["command"],
}


def register_shell_tool(registry, root: Path, logger) -> None:
    registry.register(
        "bash",
        "Execute a shell command. Returns stdout+stderr, truncated to 10,000 chars.",
        BASH_SCHEMA,
        lambda args: run_shell(root, logger, args["command"], int(args.get("timeout", 60))),
    )


def run_shell(root: Path, logger, command: str, timeout: int) -> str:
    if is_dangerous_command(command):
        return "[error] Dangerous operation has been rejected."
    if is_delete_command(command) and not delete_is_confirmed():
        return "[error] User confirmation is required before deleting files."
    logger.info("Shell command: %s", command)
    try:
        completed = subprocess.run(
            command,
            shell=True,
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return f"[error] Command timed out after {timeout} seconds"
    output = f"[exit_code={completed.returncode}]\nSTDOUT:\n{completed.stdout}\nSTDERR:\n{completed.stderr}"
    return output[:10000] + ("\n...[truncated]" if len(output) > 10000 else "")
