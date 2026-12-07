"""Ordered retained capture members; logical capture identity survives rotation."""

from pathlib import Path, PurePosixPath
from typing import Any

from pvcomm.storage.hashing import file_sha256


def capture_members(root: Path, capture: dict[str, Any]) -> list[tuple[Path, str]]:
    records = capture.get("shards", [capture])
    if not records:
        raise ValueError("capture has no retained members")
    result = []
    seen: set[str] = set()
    for record in records:
        name = record["path"]
        relative = PurePosixPath(name)
        if (
            relative.is_absolute()
            or ".." in relative.parts
            or "\\" in name
            or ":" in name
            or name in seen
        ):
            raise ValueError("unsafe or duplicate retained capture member")
        path = root / name
        path.resolve().relative_to(root.resolve())
        if path.is_symlink():
            raise ValueError("capture evidence cannot be a symlink")
        expected = record["sha256"]
        if not isinstance(expected, str) or len(expected) != 64:
            raise ValueError("capture member lacks a SHA256 digest")
        seen.add(name)
        result.append((path, expected))
    return result


def capture_integrity(root: Path, capture: dict[str, Any]) -> bool:
    return all(file_sha256(path) == digest for path, digest in capture_members(root, capture))
