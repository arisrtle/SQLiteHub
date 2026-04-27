from __future__ import annotations

import json
import logging
from typing import Callable


class ToolRegistry:
    def __init__(self, logger: logging.Logger):
        self.logger = logger
        self.tools: dict[str, dict] = {}

    def register(self, name: str, description: str, parameters: dict, handler: Callable):
        self.tools[name] = {
            "schema": {
                "type": "function",
                "function": {"name": name, "description": description, "parameters": parameters},
            },
            "handler": handler,
        }

    def get_openai_schemas(self) -> list[dict]:
        return [item["schema"] for item in self.tools.values()]

    def execute(self, name: str, arguments: dict | str) -> str:
        if name not in self.tools:
            return f"[error] Tool not found: {name}"
        parsed = arguments
        if isinstance(arguments, str):
            try:
                parsed = json.loads(arguments or "{}")
            except json.JSONDecodeError as exc:
                return f"[error] Invalid JSON arguments for {name}: {exc}"
        try:
            self.logger.info("Tool call: %s %s", name, parsed)
            return str(self.tools[name]["handler"](parsed))
        except Exception as exc:  # noqa: BLE001
            self.logger.exception("Tool execution failed: %s", name)
            return f"[error] {exc}"
