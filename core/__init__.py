from __future__ import annotations

import logging
import os
from datetime import datetime
from pathlib import Path

import yaml
from dotenv import load_dotenv
from rich.logging import RichHandler

from core.agent import Agent
from core.llm import LLM, PROVIDERS
from core.skills import SkillLoader
from core.tools import ToolRegistry
from tools_builtin.file_ops import register_file_tools
from tools_builtin.shell import register_shell_tool
from tools_builtin.skill_ops import register_skill_tool

_LOGGER: logging.Logger | None = None


def ensure_directories(root: Path) -> None:
    for name in ["workspace", "uploads", "logs", "data"]:
        (root / name).mkdir(parents=True, exist_ok=True)


def load_config(root: Path) -> dict:
    load_dotenv(root / ".env")
    with (root / "config.yaml").open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def setup_logging(root: Path) -> logging.Logger:
    global _LOGGER
    if _LOGGER is not None:
        return _LOGGER
    ensure_directories(root)
    logger = logging.getLogger("mini_agent")
    logger.setLevel(logging.DEBUG)
    logger.propagate = False
    if logger.handlers:
        _LOGGER = logger
        return logger
    log_file = root / "logs" / f"agent-{datetime.now():%Y-%m-%d}.log"
    formatter = logging.Formatter("[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s")
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    rich_handler = RichHandler(rich_tracebacks=True, show_path=False)
    rich_handler.setLevel(logging.INFO)
    rich_handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(file_handler)
    logger.addHandler(rich_handler)
    _LOGGER = logger
    return logger


def create_skill_loader(root: Path, config: dict) -> SkillLoader:
    skills_conf = config.get("skills", {})
    skills_dir = (root / skills_conf.get("dir", "./skills")).resolve()
    loader = SkillLoader(skills_dir, skills_conf.get("enabled"))
    loader.scan()
    return loader


def create_tool_registry(root: Path, skill_loader: SkillLoader, logger: logging.Logger) -> ToolRegistry:
    registry = ToolRegistry(logger)
    register_file_tools(registry, root)
    register_shell_tool(registry, root, logger)
    register_skill_tool(registry, skill_loader)
    return registry


def create_llm(root: Path, config: dict, provider_name: str | None = None) -> LLM:
    provider = provider_name or config.get("active_provider", "kimi")
    provider_conf = config.get("providers", {}).get(provider, {})
    meta = PROVIDERS[provider]
    api_key = os.getenv(meta["env_key"], "")
    if not api_key:
        raise RuntimeError(f"Missing API key: {meta['env_key']}")
    return LLM(provider, api_key, provider_conf.get("model"))


def build_agent(root: Path, provider_name: str | None = None) -> tuple[Agent, dict]:
    ensure_directories(root)
    config = load_config(root)
    logger = setup_logging(root)
    skill_loader = create_skill_loader(root, config)
    tool_registry = create_tool_registry(root, skill_loader, logger)
    llm = create_llm(root, config, provider_name)
    max_iterations = config.get("agent", {}).get("max_iterations", 15)
    agent = Agent(llm, skill_loader, tool_registry, max_iterations=max_iterations, logger=logger)
    return agent, config


def provider_status() -> list[dict]:
    return [
        {
            "name": name,
            "supports_vision": meta["supports_vision"],
            "configured": bool(os.getenv(meta["env_key"], "")),
        }
        for name, meta in PROVIDERS.items()
    ]
