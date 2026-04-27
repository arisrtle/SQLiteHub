from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import yaml

NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


@dataclass
class SkillMeta:
    name: str
    description: str
    path: Path
    extra: dict = field(default_factory=dict)


class SkillLoader:
    def __init__(self, skills_dir: Path, enabled: Optional[list[str]] = None):
        self.skills_dir = skills_dir
        self.enabled = enabled
        self.catalog: dict[str, SkillMeta] = {}

    def scan(self) -> None:
        self.catalog.clear()
        if not self.skills_dir.exists():
            return
        for folder in sorted(self.skills_dir.iterdir()):
            skill_file = folder / "SKILL.md"
            if not folder.is_dir() or not skill_file.exists():
                continue
            meta, _ = self._parse_skill_file(skill_file)
            if self.enabled is not None and meta["name"] not in self.enabled:
                continue
            self._validate_meta(meta)
            extra = {key: value for key, value in meta.items() if key not in {"name", "description"}}
            self.catalog[meta["name"]] = SkillMeta(meta["name"], meta["description"], folder, extra)

    def get_catalog_text(self) -> str:
        if not self.catalog:
            return "Available skills: none."
        lines = ["Available skills (use activate_skill to load details):"]
        for name, meta in self.catalog.items():
            lines.append(f"- {name}: {meta.description}")
        return "\n".join(lines)

    def load_body(self, name: str) -> str:
        if name not in self.catalog:
            raise KeyError(name)
        _, body = self._parse_skill_file(self.catalog[name].path / "SKILL.md")
        return body.strip()

    def _parse_skill_file(self, path: Path) -> tuple[dict, str]:
        text = path.read_text(encoding="utf-8")
        if not text.startswith("---"):
            raise ValueError(f"{path} missing YAML frontmatter")
        parts = text.split("---", 2)
        if len(parts) < 3:
            raise ValueError(f"{path} frontmatter malformed")
        meta = yaml.safe_load(parts[1]) or {}
        return meta, parts[2]

    def _validate_meta(self, meta: dict) -> None:
        name = meta.get("name", "")
        desc = meta.get("description", "")
        if not isinstance(name, str) or not name or len(name) > 64 or not NAME_RE.match(name):
            raise ValueError(f"Invalid skill name: {name!r}")
        if not isinstance(desc, str) or not desc or len(desc) > 1024 or "<" in desc or ">" in desc:
            raise ValueError(f"Invalid skill description for {name}")
