"""The details notebook is committed clean and only reads: executed outputs would put pulled data into git."""
import ast
import json

from ig_oas.config import ROOT

NOTEBOOK = ROOT / "notebook" / "IG_score_details.ipynb"


def code_cells() -> list[dict]:
    return [c for c in json.loads(NOTEBOOK.read_text(encoding="utf-8"))["cells"] if c["cell_type"] == "code"]


def test_the_notebook_is_committed_without_outputs():
    cells = code_cells()
    assert len(cells) >= 10 and all(c["outputs"] == [] and c["execution_count"] is None for c in cells)


def test_every_code_cell_parses_and_none_of_them_writes_a_record():
    sources = ["".join(c["source"]) for c in code_cells()]
    for source in sources:
        ast.parse(source)
    text = "\n".join(sources)
    assert text.startswith("import sys, os, platform")                          # the environment check comes first
    for writer in ("target_store.append", "log_gate_failure", "log_tripwires", "records.submit", "record_all", "reading.record(", "to_parquet", "to_csv", "write_text"):
        assert writer not in text
