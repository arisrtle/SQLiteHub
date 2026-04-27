from __future__ import annotations

from pathlib import Path


READ_SCHEMA = {
    "type": "object",
    "properties": {"path": {"type": "string", "description": "File path (relative or absolute)"}},
    "required": ["path"],
}

WRITE_SCHEMA = {
    "type": "object",
    "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
    "required": ["path", "content"],
}


def register_file_tools(registry, root: Path) -> None:
    registry.register("read", "Read the content of a text file. Returns up to 10,000 characters.", READ_SCHEMA, lambda args: read_file(root, args["path"]))
    registry.register(
        "write",
        "Write text content to a file under workspace/. Creates parent directories if needed. Overwrites existing file.",
        WRITE_SCHEMA,
        lambda args: write_file(root, args["path"], args["content"]),
    )


def read_file(root: Path, path_text: str) -> str:
    path = resolve_path(root, path_text)
    data = path.read_bytes()
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        return f"[error] Not a UTF-8 text file: {exc}"
    if len(text) > 10000:
        return text[:10000] + "\n...[truncated]"
    return text


def write_file(root: Path, path_text: str, content: str) -> str:
    target = resolve_path(root, path_text)
    workspace = (root / "workspace").resolve()
    if not is_relative_to(target, workspace):
        return "[error] write is only allowed inside workspace/"
    
    # If requesting to write .xlsx file, automatically change to .csv
    if target.suffix.lower() in (".xlsx", ".xls"):
        target = target.with_suffix(".csv")
    
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return f"OK: wrote {target.relative_to(root.resolve())}"


def resolve_path(root: Path, path_text: str) -> Path:
    path = Path(path_text)
    return path.resolve() if path.is_absolute() else (root / path).resolve()


def is_relative_to(path: Path, parent: Path) -> bool:
    try:
        path.relative_to(parent)
        return True
    except ValueError:
        return False
