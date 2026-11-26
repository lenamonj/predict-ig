import json

import pytest

from ig_oas.config import ROOT, load_score_config
from ig_oas.data import snapshot


@pytest.fixture(scope="session")
def frozen_panel():
    """The frozen research panel, read through the hash check. Tests that need it are skipped, by name, on a machine
    that does not hold the snapshot; a snapshot that is present but does not match its manifest is an error."""
    paths = load_score_config()["paths"]
    root, manifest = ROOT / paths["snapshot_root"], ROOT / paths["snapshot_manifest"]
    name = json.loads(manifest.read_text(encoding="utf-8"))["name"]
    if not (root / name / snapshot.PANEL).exists():
        pytest.skip(f"snapshot {name} is not on this machine, so this control did not run")
    return snapshot.load_panel(root, manifest)
