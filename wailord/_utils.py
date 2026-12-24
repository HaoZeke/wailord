import errno
import os
import re
from pathlib import Path

# One path component written from experiment YAML, XYZ labels, or basis names.
# Slashes, control characters, and shell metacharacters are rejected.
_SEGMENT_RE = re.compile(r"^[A-Za-z0-9._+\-(),* ]+$")


class MissingVariableError(KeyError):
    """Raised when a DotDict key or attribute is missing."""


def encode_spin(spin: str) -> str:
    """Folder name for an ORCA charge/multiplicity line.

    Single digits stay ``spin_01`` so existing trees keep their paths.
    Multi-digit parts keep a separator (``10 2`` -> ``spin_10_2``).
    """
    parts = str(spin).split()
    if (
        len(parts) == 2
        and len(parts[0]) == 1
        and len(parts[1]) == 1
        and parts[0].isdigit()
        and parts[1].isdigit()
    ):
        return f"spin_{parts[0]}{parts[1]}"
    if len(parts) >= 2:
        return "spin_" + "_".join(parts)
    compact = str(spin).replace(" ", "")
    return f"spin_{compact}"


def decode_spin_line(folder_name: str) -> str:
    """Inverse of :func:`encode_spin` for the ORCA ``* xyz`` charge line."""
    raw = str(folder_name).removeprefix("spin_")
    if "_" in raw:
        return " ".join(piece for piece in raw.split("_") if piece != "")
    if len(raw) >= 2 and raw[0].isdigit():
        return f"{raw[0]} {raw[1:]}"
    return raw


def get_project_root() -> Path:
    """
    A helper to obtain the project root path
    From here: https://stackoverflow.com/a/53465812/1895378
    """
    return Path(__file__).parent.parent


def safe_segment(value: str, field: str) -> str:
    """Return ``value`` when it is a single safe path / token component."""
    if (
        not isinstance(value, str)
        or _SEGMENT_RE.fullmatch(value) is None
        or value.strip() in {".", ".."}
    ):
        raise ValueError(f"unsafe {field}: {value!r}")
    return value


def safe_relative(value: str, field: str) -> Path:
    """Return a relative path whose every component is a safe segment."""
    if not isinstance(value, str) or not value or "\\" in value or "\x00" in value:
        raise ValueError(f"unsafe {field}: {value!r}")
    path = Path(value)
    if path.is_absolute() or not path.parts:
        raise ValueError(f"unsafe {field}: {value!r}")
    for part in path.parts:
        safe_segment(part, field)
    return Path(*path.parts)


def ensure_output_dir(root: Path, relative: Path) -> Path:
    """Create ``relative`` under ``root`` and refuse escape or symlink hops."""
    root = root.resolve()
    relative = Path(relative)
    if relative.is_absolute() or not relative.parts:
        raise ValueError(f"unsafe output directory: {relative}")
    cur = root
    for part in relative.parts:
        safe_segment(part, "output path")
        cur = cur / part
        if cur.is_symlink():
            raise ValueError(f"refusing to write through symlink {cur}")
        if not cur.exists():
            try:
                os.mkdir(cur)
            except FileExistsError:
                if cur.is_symlink() or not cur.is_dir():
                    raise ValueError(f"refusing to write through {cur}") from None
        elif not cur.is_dir():
            raise ValueError(f"output path is not a directory: {cur}")
    resolved = cur.resolve()
    if not resolved.is_relative_to(root):
        raise ValueError(f"output path escapes {root}: {relative}")
    return cur


def ensure_output_file(root: Path, relative: Path) -> Path:
    """Return a file path under ``root``, creating parents and refusing symlinks."""
    root = root.resolve()
    relative = Path(os.path.normpath(relative))
    if (
        relative.is_absolute()
        or not relative.parts
        or any(part in {".", ".."} for part in relative.parts)
    ):
        raise ValueError(f"unsafe output file: {relative}")
    parent = relative.parent
    if parent.parts:
        parent_dir = ensure_output_dir(root, parent)
    else:
        parent_dir = root
    safe_segment(relative.name, "output file")
    dest = parent_dir / relative.name
    if dest.is_symlink():
        raise ValueError(f"refusing to write through symlink {dest}")
    if dest.exists() and not dest.is_file():
        raise ValueError(f"output path is not a file: {dest}")
    resolved = dest.parent.resolve() / dest.name
    if not resolved.is_relative_to(root):
        raise ValueError(f"output path escapes {root}: {relative}")
    return dest


def _open_nofollow(path: Path, *, append: bool = False):
    flags = os.O_WRONLY | os.O_NOFOLLOW
    if append:
        flags |= os.O_APPEND
    else:
        flags |= os.O_CREAT | os.O_TRUNC
    try:
        return os.open(path, flags, 0o644)
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise ValueError(f"refusing to write through symlink {path}") from exc
        raise


def write_bytes_nofollow(path: Path, data: bytes) -> None:
    """Write ``data`` to ``path`` without following a final symlink."""
    fd = _open_nofollow(Path(path), append=False)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)


def write_text_nofollow(path: Path, text: str) -> None:
    """Write text to ``path`` without following a final symlink."""
    write_bytes_nofollow(Path(path), text.encode("utf-8"))


def open_text_nofollow(path: Path, mode: str = "w"):
    """Open ``path`` for text write/append without following a final symlink."""
    if mode not in {"w", "a"}:
        raise ValueError(f"unsupported write mode {mode!r}")
    fd = _open_nofollow(Path(path), append=mode == "a")
    return os.fdopen(fd, mode, encoding="utf-8", newline="\n")


def repkey(fname, repobj):
    """
    A helper function to deal with replacements in files
    repobj: A dictionary with "prev" and "to" keys
    """
    assert len(repobj["prev"]) == len(
        repobj["to"]
    ), "The replacement dictionary must contain as many targets as values"
    with open(fname, "r", encoding="utf-8") as f:
        fInp = f.read()
    for prev, nxt in zip(repobj["prev"], repobj["to"]):
        if not isinstance(nxt, str) or "\n" in nxt or "\r" in nxt or "\x00" in nxt:
            raise ValueError("replacement text must be a single line")
        fInp = fInp.replace(prev, nxt)
    write_text_nofollow(Path(fname), fInp)


class DotDict(dict):
    """
    Modified dictionary class for accessing key:val via dot notation.
    Inspired by the MIT licensed (defunct) Konfik library
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for key in self.keys():
            if isinstance(self[key], dict):
                self[key] = DotDict(self[key])

    def __getitem__(self, key):
        if isinstance(key, str):
            try:
                return super().__getitem__(key)
            except KeyError:
                raise MissingVariableError(f"No such variable '{key}' exists") from None
        else:
            raise TypeError("Key must be a string")

    def __setitem__(self, key, value):
        if isinstance(value, dict) and not isinstance(value, DotDict):
            value = DotDict(value)
        super().__setitem__(key, value)

    def __getattr__(self, key):
        if key.startswith("__") and key.endswith("__"):
            raise AttributeError(key)
        return self.__getitem__(key)

    def __setattr__(self, key, value):
        if key.startswith("__") and key.endswith("__"):
            super().__setattr__(key, value)
        else:
            self.__setitem__(key, value)

    def __delattr__(self, key):
        if key in self:
            del self[key]
        else:
            super().__delattr__(key)
