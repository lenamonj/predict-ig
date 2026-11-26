import pandas as pd
import pytest

from ig_oas.data import snapshot


def make_cache(tmp_path):
    cache = tmp_path / "cache"
    cache.mkdir()
    pd.DataFrame({"a": [1.0, 2.0]}).to_parquet(cache / "research_panel.parquet")
    pd.DataFrame({"a": [3.0]}).to_parquet(cache / "fred_X.parquet")
    (cache / "notes.txt").write_text("ignored")
    return cache


def test_freeze_copies_parquet_files_and_hashes_them(tmp_path):
    cache = make_cache(tmp_path)
    man = snapshot.freeze(cache, tmp_path / "snaps", tmp_path / "manifest.json", "2026-11-08")
    assert man["name"] == "2026-11-08" and set(man["files"]) == {"research_panel.parquet", "fred_X.parquet"}
    assert man["files"]["fred_X.parquet"] == snapshot.sha256(cache / "fred_X.parquet")
    assert snapshot.load_panel(tmp_path / "snaps", tmp_path / "manifest.json").equals(pd.read_parquet(cache / "research_panel.parquet"))


def test_freeze_refuses_to_overwrite_a_snapshot_or_a_manifest(tmp_path):
    cache = make_cache(tmp_path)
    snapshot.freeze(cache, tmp_path / "snaps", tmp_path / "manifest.json", "2026-11-08")
    with pytest.raises(snapshot.SnapshotError, match="manifest already exists"):
        snapshot.freeze(cache, tmp_path / "snaps", tmp_path / "manifest.json", "2026-12-01")   # a second snapshot under the same manifest
    with pytest.raises(snapshot.SnapshotError, match="snapshot 2026-11-08 exists"):
        snapshot.freeze(cache, tmp_path / "snaps", tmp_path / "other.json", "2026-11-08")
    assert not (tmp_path / "snaps" / "2026-12-01").exists() and not (tmp_path / "other.json").exists()


def test_load_panel_raises_on_missing_manifest_and_on_a_changed_file(tmp_path):
    with pytest.raises(snapshot.SnapshotError, match="manifest"):
        snapshot.load_panel(tmp_path / "snaps", tmp_path / "manifest.json")
    cache = make_cache(tmp_path)
    snapshot.freeze(cache, tmp_path / "snaps", tmp_path / "manifest.json", "2026-11-08")
    pd.DataFrame({"a": [9.0]}).to_parquet(tmp_path / "snaps" / "2026-11-08" / "research_panel.parquet")
    with pytest.raises(snapshot.SnapshotError, match="hash"):
        snapshot.load_panel(tmp_path / "snaps", tmp_path / "manifest.json")
