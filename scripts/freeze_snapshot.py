"""Build the research panel from the current pulls and freeze the cache into a dated snapshot with a hash manifest.

A snapshot is the evidence base and the composite pin belongs to it, so this is run once per snapshot and refuses to
replace an existing manifest: a new snapshot is a change-control step (model document, section 8).

Usage: python scripts/freeze_snapshot.py <name>      (for example 2026-11-08)
"""
import sys

import pandas as pd

from ig_oas.config import ROOT, load_score_config, load_series_map, load_settings
from ig_oas.data import snapshot
from ig_oas.pipeline import build_panel_with_status


def main(name: str) -> None:
    paths, settings = load_score_config()["paths"], load_settings()
    manifest_file, cache = ROOT / paths["snapshot_manifest"], ROOT / settings["paths"]["cache"]
    if manifest_file.exists():
        sys.exit(f"{manifest_file.name} exists: a new snapshot is a change-control step and needs a new composite pin")
    panel, _ = build_panel_with_status(settings, load_series_map(), pd.Timestamp.today().normalize())
    panel.to_parquet(cache / snapshot.PANEL)
    manifest = snapshot.freeze(cache, ROOT / paths["snapshot_root"], manifest_file, name)
    print(f"snapshot {name}: {len(manifest['files'])} files")
    print(f"panel sha256 {manifest['files'][snapshot.PANEL]}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
