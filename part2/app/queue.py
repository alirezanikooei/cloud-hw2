"""Queue stored as one UTF-8 name per line."""

from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


class QueueUnavailable(RuntimeError):
    """The configured queue storage could not respond."""


def validate_name(name: str) -> str:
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


@contextmanager
def _locked(path: Path):
    # Lock a stable inode shared by all replicas, even when queue.txt is replaced.
    with path.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def join(path: str | Path, name: str) -> int:
    """Append a name and return the queue length after the append."""
    name = validate_name(name)
    path = Path(path)
    with _locked(path):
        ticket = len(_read_names(path)) + 1
        with path.open("a", encoding="utf-8") as queue:
            queue.write(name + "\n")
        return ticket


def take(path: str | Path) -> str:
    """Remove and return the first name, or raise LookupError."""
    path = Path(path)
    if not path.parent.is_dir():
        raise LookupError("empty")
    with _locked(path):
        names = _read_names(path)
        if not names:
            raise LookupError("empty")
        temp_path = None
        try:
            with NamedTemporaryFile(
                mode="w", dir=path.parent, encoding="utf-8", delete=False
            ) as temp:
                temp_path = Path(temp.name)
                temp.writelines(name + "\n" for name in names[1:])
            os.replace(temp_path, path)
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)
        return names[0]
