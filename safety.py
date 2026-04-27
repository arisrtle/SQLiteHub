from __future__ import annotations

import re
from pathlib import Path
from threading import local

REQUEST_POLICY = local()

DANGEROUS_REQUEST_PATTERNS = [
    r"\bshutdown\b",
    r"\breboot\b",
    r"\bpoweroff\b",
    r"\bhalt\b",
    r"\binit 0\b",
    r"\bformat\b",
    r"\bmkfs\b",
    r"\bdiskpart\b",
    r"\bclean all\b",
    r"\bclean\b",
    r"\bdel\s+/f\s+/s\b",
    r"shutdown computer",
    r"restart computer",
    r"format",
    r"wipe disk",
    r"erase disk",
]

DELETE_REQUEST_PATTERNS = [
    r"\bdelete\b",
    r"\bremove\b",
    r"\berase\b",
    r"\brm\b",
    r"\bdel\b",
    r"delete",
    r"remove",
    r"remove file",
    r"clean files",
]

DANGEROUS_COMMAND_PATTERNS = [
    r"\bshutdown\b",
    r"\breboot\b",
    r"\bpoweroff\b",
    r"\bhalt\b",
    r"\binit 0\b",
    r"\bformat\b",
    r"\bmkfs\b",
    r"\bdiskpart\b",
    r"\bclean all\b",
]

DELETE_COMMAND_PATTERNS = [
    r"(^|[\s;&|])rm\s+",
    r"(^|[\s;&|])del\s+",
    r"(^|[\s;&|])erase\s+",
    r"(^|[\s;&|])rmdir\s+",
    r"(^|[\s;&|])rd\s+",
    r"(^|[\s;&|])Remove-Item\b",
]

DELETE_PREFIX_RE = re.compile(
    r"^(delete|remove|erase|del|remove file|clean files|delete|remove|erase|del)\s*",
    flags=re.IGNORECASE
)


def is_dangerous_request(text: str) -> bool:
    return any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in DANGEROUS_REQUEST_PATTERNS)


def is_delete_request(text: str) -> bool:
    if is_dangerous_request(text):
        return False
    return any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in DELETE_REQUEST_PATTERNS)


def is_dangerous_command(command: str) -> bool:
    return any(re.search(pattern, command, flags=re.IGNORECASE) for pattern in DANGEROUS_COMMAND_PATTERNS)


def is_delete_command(command: str) -> bool:
    return any(re.search(pattern, command, flags=re.IGNORECASE) for pattern in DELETE_COMMAND_PATTERNS)


def set_request_policy(delete_confirmed: bool) -> object:
    previous = getattr(REQUEST_POLICY, "delete_confirmed", False)
    REQUEST_POLICY.delete_confirmed = delete_confirmed
    return previous


def reset_request_policy(token: object) -> None:
    REQUEST_POLICY.delete_confirmed = bool(token)


def delete_is_confirmed() -> bool:
    return bool(getattr(REQUEST_POLICY, "delete_confirmed", False))


def extract_delete_targets(text: str) -> list[str]:
    candidates = []

    # Extract quoted strings
    for match in re.findall(r'"([^"]+)"|\'([^\']+)\'', text):
        value = next((item for item in match if item), "")
        if value:
            candidates.append(value)

    # Extract file-like paths
    for token in re.findall(
        r'([A-Za-z]:\\[^\s,，。；;]+|\.{0,2}[\\/][^\s,，。；;]+|workspace[\\/][^\s,，。；;]+|[^\s,，。；;]+?\.[A-Za-z0-9]{1,8})',
        text
    ):
        candidates.append(token)

    unique = []
    seen = set()

    for item in candidates:
        cleaned = DELETE_PREFIX_RE.sub("", item.strip().strip("'\""))
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            unique.append(cleaned)

    return unique


def resolve_delete_targets(root: Path, raw_targets: list[str]) -> tuple[list[Path], list[str]]:
    workspace = (root / "workspace").resolve()
    resolved: list[Path] = []
    errors: list[str] = []

    for raw in raw_targets:
        candidate = Path(raw)

        if candidate.is_absolute():
            path = candidate.resolve()
        elif len(candidate.parts) == 1:
            path = (workspace / candidate).resolve()
        else:
            path = (root / candidate).resolve()

        # Ensure path is inside workspace
        try:
            path.relative_to(workspace)
        except ValueError:
            errors.append(f"{raw}: only files inside workspace/ are allowed to be deleted")
            continue

        if not path.exists():
            errors.append(f"{raw}: file does not exist")
            continue

        if path.is_dir():
            errors.append(f"{raw}: directory deletion is not allowed, only files can be deleted")
            continue

        resolved.append(path)

    return resolved, errors
