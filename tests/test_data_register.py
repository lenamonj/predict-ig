import re

from ig_oas import reading
from ig_oas.config import ROOT, load_score_config, load_settings


def test_register_lists_exactly_the_model_inputs_and_the_target():
    text = (ROOT / "docs" / "model" / "data_register.md").read_text(encoding="utf-8")
    listed = set(re.findall(r"^\| `([^`]+)` \|", text, flags=re.MULTILINE))
    cfg = load_score_config()
    assert listed == set(reading.model_inputs(cfg, load_settings())) | {cfg["target"]}
