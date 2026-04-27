from __future__ import annotations


ACTIVATE_SCHEMA = {
    "type": "object",
    "properties": {"name": {"type": "string", "description": "Exact skill name from the catalog"}},
    "required": ["name"],
}


def register_skill_tool(registry, skill_loader) -> None:
    registry.register(
        "activate_skill",
        "Load the full instructions of a specific skill. Use this BEFORE running any skill-related command.",
        ACTIVATE_SCHEMA,
        lambda args: load_skill(skill_loader, args["name"]),
    )


def load_skill(skill_loader, name: str) -> str:
    try:
        return skill_loader.load_body(name)
    except KeyError:
        available = ", ".join(sorted(skill_loader.catalog))
        return f"Error: skill '{name}' not found. Available: {available}"
