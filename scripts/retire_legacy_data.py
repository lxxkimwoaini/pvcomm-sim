"""Explicit, content-inventoried retirement of generated legacy payloads only.

Keep source/configuration/weather/reports/indices in place. Never remove an input
root or follow a symbolic link. Run first without --execute, review its manifest,
then pass that exact manifest with --execute. New V2 evidence is protected.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import shutil
import time
from pathlib import Path
from typing import Any


def sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inventory(path: Path) -> dict[str, Any]:
    if path.is_symlink() or path.resolve() != path.absolute():
        raise ValueError(f"symlink or unresolved path: {path}")
    files = [path] if path.is_file() else sorted(p for p in path.rglob("*") if p.is_file())
    if path.is_dir() and any(p.is_symlink() or os.path.ismount(p) for p in path.rglob("*")):
        raise ValueError(f"symlink or nested mount: {path}")
    if os.path.ismount(path):
        raise ValueError(f"mount target: {path}")
    return dict(
        path=str(path),
        files=len(files),
        bytes=sum(p.stat().st_size for p in files),
        allocated_bytes=sum(getattr(p.stat(), "st_blocks", 0) * 512 for p in files),
        entries=[
            dict(path=str(p.relative_to(path)) if p != path else ".", bytes=p.stat().st_size)
            for p in files
        ],
    )


def discover(roots: list[Path], protected: list[Path]) -> dict[str, Any]:
    def permitted(p: Path) -> bool:
        return not any(p.is_relative_to(k) or k.is_relative_to(p) for k in protected)

    targets: set[Path] = set()
    runs = []
    for root in roots:
        if root.resolve() != root.absolute() or not root.is_dir() or not permitted(root):
            raise ValueError(f"invalid inspection root: {root}")
        for folder, dirs, files in os.walk(root, followlinks=False):
            dirs[:] = [
                d
                for d in dirs
                if d not in {".git", "node_modules", ".venv", "sources", "source"}
                and not (Path(folder) / d).is_symlink()
            ]
            p = Path(folder)
            if "manifest.json" in files:
                try:
                    m = json.loads((p / "manifest.json").read_bytes())
                except (ValueError, OSError):
                    continue
                if "run_id" in m and "captures" in m:
                    runs.append(
                        dict(
                            path=str(p),
                            run_id=m["run_id"],
                            manifest_sha256=sha(p / "manifest.json"),
                            captures=m["captures"],
                        )
                    )
                    for name in ("raw", "parsed", "observed", "parquet"):
                        if (p / name).is_dir():
                            targets.add(p / name)
                    for f in (p / "truth").glob("*.jsonl"):
                        targets.add(f)
            if "release.json" in files and (p / "runs.jsonl").exists():
                release = json.loads((p / "release.json").read_bytes())
                if release.get("version") in {"1.0", "0.5.1", "0.5"}:
                    targets.update(p.rglob("*.parquet"))
    ordered = sorted(targets, key=lambda p: (len(p.parts), str(p)))
    final: list[Path] = []
    selected: set[Path] = set()
    for path in ordered:
        if not permitted(path) or not any(path.is_relative_to(r) for r in roots):
            raise ValueError(f"protected/escaped target: {path}")
        if not any(parent in selected for parent in path.parents):
            final.append(path)
            selected.add(path)
    return dict(
        created_utc_s=time.time(),
        roots=list(map(str, roots)),
        protected=list(map(str, protected)),
        targets=[inventory(p) for p in final],
        runs=runs,
        policy=(
            "generated communication/physical payloads and dataset Parquet only; "
            "metadata/weather/source retained"
        ),
    )


def active_references(targets: list[Path]) -> list[dict[str, Any]]:
    if not Path("/proc").is_dir():
        raise RuntimeError("execute requires Linux /proc; use native audited tools on Windows")
    found = []
    for proc in Path("/proc").iterdir():
        if not proc.name.isdigit():
            continue
        links = [proc / "cwd", proc / "exe"]
        with contextlib.suppress(FileNotFoundError, PermissionError):
            links += list((proc / "fd").iterdir())
        for link in links:
            try:
                raw = os.readlink(link)
                if raw.startswith("/") and any(Path(raw).is_relative_to(t) for t in targets):
                    found.append(dict(pid=int(proc.name), link=str(link), target=raw))
            except (FileNotFoundError, PermissionError, OSError):
                pass
    return found


def execute(manifest: dict[str, Any], output: Path) -> None:
    roots = [Path(p) for p in manifest["roots"]]
    protected = [Path(p) for p in manifest["protected"]]
    targets = [Path(v["path"]) for v in manifest["targets"]]
    for spec, path in zip(manifest["targets"], targets, strict=True):
        if not any(path.is_relative_to(r) and path != r for r in roots):
            raise ValueError("target outside explicit root")
        if any(path.is_relative_to(p) or p.is_relative_to(path) for p in protected):
            raise ValueError("protected target")
        if inventory(path) != spec:
            raise ValueError(f"target changed since inventory: {path}")
    refs = active_references(targets)
    if refs:
        raise ValueError(f"active references: {refs}")
    output.mkdir(parents=True, exist_ok=False)
    # Keep parser hash/provenance summaries before retiring its payload tree.
    for index, path in enumerate(targets):
        if path.is_dir():
            for f in path.rglob("*.json"):
                if (
                    f.name in {"manifest.json", "report.json", "summary.json"}
                    and f.stat().st_size < 5_000_000
                ):
                    dest = output / "parser-metadata" / str(index) / f.relative_to(path)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(f, dest)
    before = shutil.disk_usage(roots[0])
    with (output / "deleted.jsonl").open("x", encoding="utf-8") as log:
        for spec, path in zip(manifest["targets"], targets, strict=True):
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
            log.write(json.dumps(dict(**spec, deleted_utc_s=time.time())) + "\n")
            log.flush()
    after = shutil.disk_usage(roots[0])
    report = dict(
        before=before._asdict(),
        after=after._asdict(),
        released_free_bytes=after.free - before.free,
        logical_deleted_bytes=sum(v["bytes"] for v in manifest["targets"]),
        targets=len(targets),
        legacy_runs=len(manifest["runs"]),
        raw_evidence_available=False,
    )
    (output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for run in manifest["runs"]:
        (Path(run["path"]) / "retirement.json").write_text(
            json.dumps(
                dict(
                    retired_utc_s=time.time(),
                    user_authorized=True,
                    raw_evidence_available=False,
                    manifest_sha256=run["manifest_sha256"],
                    cleanup_report=str(output / "report.json"),
                ),
                indent=2,
            ),
            encoding="utf-8",
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, nargs="+")
    parser.add_argument("--protect", type=Path, nargs="+", default=[])
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--execute", type=Path, help="new external evidence directory")
    args = parser.parse_args()
    if args.execute:
        execute(json.loads(args.manifest.read_bytes()), args.execute)
    else:
        result = discover(args.root, args.protect)
        with args.manifest.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2)
        print(
            json.dumps(
                dict(
                    targets=len(result["targets"]),
                    bytes=sum(v["bytes"] for v in result["targets"]),
                    runs=len(result["runs"]),
                )
            )
        )


if __name__ == "__main__":
    main()
