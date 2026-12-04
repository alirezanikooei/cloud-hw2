"""Queue stored as one UTF-8 name per line."""

from pathlib import Path
from time import sleep


def _validated_name(name: str) -> str:
    if not isinstance(name, str):
        raise ValueError("invalid name")
    trimmed = name.strip()
    if not trimmed or len(trimmed) > 40 or len(("x" + name + "x").splitlines()) != 1:
        raise ValueError("invalid name")
    try:
        trimmed.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ValueError("invalid name") from error
    return trimmed


def _read_names(path: Path) -> list[str]:
    try:
        return path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return []


def join(path: str | Path, name: str) -> int:
    """Append a name and return the queue length after the append."""
    name = _validated_name(name)
    path = Path(path)
    ticket = len(_read_names(path)) + 1
    # Give overlapping requests time to see the same initial queue length.
    sleep(0.01)
    with path.open("a", encoding="utf-8") as queue:
        queue.write(name + "\n")
    return ticket


def take(path: str | Path) -> str:
    """Remove and return the first name, or raise LookupError."""
    path = Path(path)
    names = _read_names(path)
    if not names:
        raise LookupError("empty")
    path.write_text("".join(name + "\n" for name in names[1:]), encoding="utf-8")
    return names[0]
