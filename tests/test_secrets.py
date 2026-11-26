"""No value from .env may appear anywhere in the repo, including run outputs."""
from pathlib import Path

import pytest
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".venv", ".git", "__pycache__", ".pytest_cache"}


def test_no_secret_in_repo():
    secrets = [v for v in dotenv_values(ROOT / ".env").values() if v and len(v) >= 8]
    if not secrets:
        pytest.skip("no .env values on this machine, so there is nothing to look for")
    hits = []
    for f in ROOT.rglob("*"):
        if not f.is_file() or f.name == ".env" or SKIP_DIRS & set(f.relative_to(ROOT).parts):
            continue
        data = f.read_bytes()
        hits += [str(f.relative_to(ROOT)) for v in secrets if v.encode() in data]
    assert not hits, f"secret value found in: {sorted(set(hits))}"
