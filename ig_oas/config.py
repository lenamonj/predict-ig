from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = ROOT / "config"


def _load(name: str) -> dict:
    with open(CONFIG_DIR / name, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_settings() -> dict:
    return _load("settings.yaml")


def load_series_map() -> dict:
    return _load("series_map.yaml")


def load_score_config() -> dict:
    return _load("score.yaml")


def load_challenger_config() -> dict:
    return _load("challenger.yaml")


def load_factors(target: str) -> dict:
    """Factor library with the TARGET input resolved to the given spread series."""
    lib = _load("factors.yaml")
    for f in lib["factors"]:
        f["inputs"] = [target if s == "TARGET" else s for s in f["inputs"]]
    return lib


def load_bloomberg_config() -> dict:
    return _load("bloomberg.yaml")


def load_factor_labels() -> dict:
    return _load("factor_labels.yaml")
