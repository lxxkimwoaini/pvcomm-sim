"""Copy existing three-site evidence to an authorized SSH host without changing bytes.

Connection arguments belong in a local ignored JSON file, never the repository.
The retained archive and per-file digest manifest allow independent verification.
"""

import argparse
import hashlib
import io
import json
import shlex
import subprocess
import tarfile
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any


def pack(inventory: Path, development: Path, plan: Path, archive: Path) -> dict[str, Any]:
    records = json.loads(inventory.read_bytes())["records"]
    valid = [r for r in records if r.get("eligible") and r["site_count"] == 3]
    if len({r["run_id"] for r in valid}) != len(valid):
        raise ValueError("duplicate imported run identity")
    manifest: dict[str, Any] = dict(
        created_at=datetime.now(UTC).isoformat(),
        files={},
        run_relocations={},
        source_inventory_sha256=hashlib.sha256(inventory.read_bytes()).hexdigest(),
        records=records,
        pairs=[],
    )
    with (
        archive.open("xb") as destination,
        tarfile.open(fileobj=destination, mode="w:gz", compresslevel=1) as bundle,
    ):

        def add(path: Path, relative: str) -> None:
            if path.is_symlink() or not path.is_file():
                raise ValueError(f"not a regular evidence file: {path}")
            before = path.stat()
            with path.open("rb") as stream:
                sha = hashlib.file_digest(stream, "sha256").hexdigest()
            bundle.add(path, arcname=relative, recursive=False)
            after = path.stat()
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise ValueError(f"source changed during copy: {path}")
            manifest["files"][relative] = dict(
                sha256=sha, bytes=before.st_size, original_path=str(path)
            )

        for record in valid:
            run_id = record["run_id"]
            if PurePosixPath(run_id).name != run_id or run_id in (".", ".."):
                raise ValueError("unsafe run identity")
            root = Path(record["path"])
            manifest["run_relocations"][run_id] = f"runs/{run_id}"
            for path in sorted(root.rglob("*")):
                if path.is_file() or path.is_symlink():
                    add(path, f"runs/{run_id}/{path.relative_to(root).as_posix()}")
            for i, report in enumerate(record.get("retained_pair_reports", [])):
                path = Path(report["path"])
                relative = f"pair_qc/{run_id}/{i}/report.json"
                add(path, relative)
                if manifest["files"][relative]["sha256"] != report["sha256"]:
                    raise ValueError("pair evidence changed")
                manifest["pairs"].append(dict(run_id=run_id, file=relative))
        for folder, prefix in ((development, "development"), (plan, "original_plan")):
            for path in sorted(folder.rglob("*")):
                if path.is_file() or path.is_symlink():
                    add(path, f"{prefix}/{path.relative_to(folder).as_posix()}")
        payload = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
        member = tarfile.TarInfo("transfer-manifest.json")
        member.size = len(payload)
        bundle.addfile(member, io.BytesIO(payload))
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--development", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--ssh-argv-json", type=Path, required=True)
    parser.add_argument("--destination", required=True)
    parser.add_argument(
        "--packed", action="store_true", help="send an already packed immutable archive"
    )
    args = parser.parse_args()
    remote = PurePosixPath(args.destination)
    if not remote.is_absolute() or ".." in remote.parts:
        raise ValueError("absolute remote evidence destination required")
    if args.packed:
        with tarfile.open(args.archive) as bundle:
            payload = bundle.extractfile("transfer-manifest.json")
            if payload is None:
                raise ValueError("archive transfer manifest missing")
            manifest = json.load(payload)
            if set(bundle.getnames()) != {*manifest["files"], "transfer-manifest.json"}:
                raise ValueError("unexpected archive member")
            # Physical archive order avoids repeatedly seeking backwards through
            # a compressed multi-run archive when manifest keys are sorted.
            for member in bundle.getmembers():
                name = member.name
                if name == "transfer-manifest.json":
                    continue
                expected = manifest["files"][name]
                if (
                    not member.isfile()
                    or PurePosixPath(name).is_absolute()
                    or ".." in PurePosixPath(name).parts
                ):
                    raise ValueError("unsafe archive member")
                stream = bundle.extractfile(member)
                checksum = hashlib.sha256()
                if stream is None:
                    raise ValueError("packed evidence payload missing")
                while chunk := stream.read(1024 * 1024):
                    checksum.update(chunk)
                if checksum.hexdigest() != expected["sha256"]:
                    raise ValueError("packed evidence hash mismatch")
    else:
        manifest = pack(args.inventory, args.development, args.plan, args.archive)
    print(
        json.dumps(
            dict(
                packed_runs=len(manifest["run_relocations"]),
                files=len(manifest["files"]),
                archive_bytes=args.archive.stat().st_size,
            )
        ),
        flush=True,
    )
    argv = json.loads(args.ssh_argv_json.read_bytes())
    target = shlex.quote(str(remote))
    with args.archive.open("rb") as stream:
        subprocess.run(
            [
                *argv,
                f"mkdir -p {shlex.quote(str(remote.parent))} && mkdir {target} "
                f"&& tar -xzf - -C {target}",
            ],
            stdin=stream,
            check=True,
        )
    # Rehash the received files, not just the transport archive.
    manifest_sha = hashlib.sha256(
        (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    ).hexdigest()
    program = """import hashlib,json,pathlib,sys
p=pathlib.Path(sys.argv[1]);raw=(p/'transfer-manifest.json').read_bytes()
assert hashlib.sha256(raw).hexdigest()==sys.argv[2], 'transport manifest changed'
m=json.loads(raw);errors=[]
for relative,expected in m['files'].items():
 f=(p/relative).resolve()
 if not f.is_relative_to(p.resolve()):raise ValueError('unsafe evidence path')
 with f.open('rb') as stream:sha=hashlib.file_digest(stream,'sha256').hexdigest()
 if f.stat().st_size!=expected['bytes'] or sha!=expected['sha256']:errors.append(relative)
r=dict(passed=not errors,files_verified=len(m['files']),
       runs=len(m['run_relocations']),errors=errors)
(p/'transfer-verification.json').write_text(json.dumps(r,indent=2)+'\\n');print(json.dumps(r));sys.exit(bool(errors))
"""
    command = f"$HOME/pvcomm-sim/.venv/bin/python -c {shlex.quote(program)} {target} {manifest_sha}"
    subprocess.run([*argv, command], check=True)


if __name__ == "__main__":
    main()
