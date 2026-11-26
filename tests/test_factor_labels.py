"""The plain factor names: one for every factor of the model, and the same words on the charts and in the README."""
import re

from ig_oas.config import ROOT, load_factor_labels, load_factors

LABELS = load_factor_labels()


def test_every_factor_of_the_model_has_a_short_plain_name():
    ids = [f["id"] for f in load_factors("BAA_LT")["factors"]]
    assert list(LABELS) == ids                                      # the same factors, in the order of factors.yaml
    assert all(isinstance(name, str) and 3 <= len(name) <= 30 for name in LABELS.values())
    assert len(set(LABELS.values())) == len(LABELS)


def test_the_readme_table_uses_the_same_codes_and_names_as_the_charts():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    rows = dict(re.findall(r"^\| \*\*([A-Z]\d)\*\* \| ([^|]+?) \|", text, flags=re.MULTILINE))
    assert rows == LABELS
