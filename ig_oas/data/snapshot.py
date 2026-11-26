"""Frozen research snapshot: the cache files copied once to a dated folder and pinned by a hash manifest."""
import hashlib
import json
import shutil
from pathlib import Path

import pandas as pd

PANEL = "research_panel.parquet"


class SnapshotError(Exception):
    pass


def sha256(f: Path) -> str:
    return hashlib.sha256(f.read_bytes()).hexdigest()


def freeze(cache_dir: Path, snapshot_root: Path, manifest_file: Path, name: str) -> dict:
    """Copy every parquet file in cache_dir to snapshot_root/name and write the manifest of their hashes.
    A manifest is written once: the evidence and the composite pin belong to the snapshot it names."""
    if manifest_file.exists():
        raise SnapshotError(f"a manifest already exists at {manifest_file}; a new snapshot replaces the evidence base and "
                            "needs a new composite pin, so it is a change-control step")
    dest = snapshot_root / name
    if dest.exists():
        raise SnapshotError(f"snapshot {name} exists at {dest}; a snapshot is written once")
    dest.mkdir(parents=True)
    files = {}
    for f in sorted(cache_dir.glob("*.parquet")):
        shutil.copy2(f, dest / f.name)
        files[f.name] = sha256(dest / f.name)
    manifest = {"name": name, "files": files}
    manifest_file.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    return manifest


def load_panel(snapshot_root: Path, manifest_file: Path) -> pd.DataFrame:
    """The frozen research panel, after its hash is checked against the manifest. Never rebuilt from live data."""
    if not manifest_file.exists():
        raise SnapshotError(f"no snapshot manifest at {manifest_file}")
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    f = snapshot_root / manifest["name"] / PANEL
    if not f.exists():
        raise SnapshotError(f"snapshot file missing: {f}")
    if sha256(f) != manifest["files"][PANEL]:
        raise SnapshotError(f"hash of {f} differs from the manifest")
    return pd.read_parquet(f)
