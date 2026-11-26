"""The home model's reference readings and the factor-by-factor comparison a new machine is checked with."""
import numpy as np
import pandas as pd

from ig_oas.backtest import reference
from ig_oas.config import load_factors, load_score_config, load_settings
from ig_oas.models import direction as D


def test_the_reference_holds_every_reading_of_the_model_on_monthly_dates():
    ref = reference.load()
    lib = load_factors("BAA_LT")
    assert list(ref.columns) == ["composite", *lib["themes"], *[f["id"] for f in lib["factors"]]]
    assert ref.index[0] == pd.Timestamp("1997-05-01") and ref.index.is_monotonic_increasing and ref.index.to_period("M").is_unique
    assert ref[["composite", *lib["themes"]]].notna().all().all() and ref.abs().max().max() <= 3.0


def test_the_reference_is_the_reading_of_the_frozen_snapshot(frozen_panel):
    """Runs only where the frozen snapshot is present."""
    ref = reference.load()
    here = reference.readings(D.run(frozen_panel, load_settings(), load_score_config()["composite"]), ref.index)
    assert np.allclose(here.to_numpy(dtype=float), ref.to_numpy(dtype=float), atol=6e-5, equal_nan=True)
    assert reference.gaps(here, ref)["ok"].all()


def test_the_committed_money_follows_where_the_index_history_begins():
    ch = {"reproduce": {"phase_mean": 344, "first_of_month": 436},
          "reproduce_from": {"2000-08-15": {"phase_mean": 378, "first_of_month": 497, "window": "2000-12 to 2019-12"}}}
    evidence = pd.Timestamp("1996-12-31")
    assert reference.committed_money(ch, pd.Timestamp("1989-06-30"), evidence) == (ch["reproduce"], "1997-05 to 2019-12")
    assert reference.committed_money(ch, pd.Timestamp("2000-08-16"), evidence)[0]["phase_mean"] == 378          # a day off is the same window
    assert reference.committed_money(ch, pd.Timestamp("2003-01-02"), evidence) == (None, "")
    from ig_oas.config import load_challenger_config
    assert load_challenger_config()["reproduce_from"]["2000-08-15"] == {"phase_mean": 378, "first_of_month": 497, "window": "2000-12 to 2019-12"}


def test_gaps_name_the_reading_that_is_off_and_say_how():
    dates = pd.bdate_range("2020-01-01", periods=40, freq="BMS")
    rng = np.random.default_rng(2)
    ref = pd.DataFrame(rng.normal(0, 1, (40, 4)), index=dates, columns=["composite", "B", "B4", "E3"])
    ref.loc[dates[:10], "E3"] = np.nan                              # the home series starts later
    here = ref.copy()
    assert reference.gaps(here, ref)["ok"].all()
    here["B4"] = here["B4"] + 0.9                                    # a wrong series: off everywhere
    here.loc[dates[:10], "E3"] = 0.5                                 # a series that starts earlier than at home
    g = reference.gaps(here.drop(columns="B"), ref)
    assert g["ok"].to_dict() == {"composite": True, "B": False, "B4": False, "E3": False}
    assert g.at["B4", "within"] == 0.0 and round(g.at["B4", "mean_gap"], 2) == 0.9 and g.at["E3", "only_here"] == 10 and g.at["E3", "within"] == 0.75
    short = ref.copy()
    short.loc[dates[10], "E3"] = np.nan                              # one month less history than at home: not a wrong input
    assert reference.gaps(short, ref).at["E3", "ok"] and reference.gaps(short, ref).at["E3", "only_home"] == 1
    lines = reference.report(g, {"B4": "MOVE level (inputs: ^MOVE)", "E3": "Real yield impulse (inputs: DFII10)"})
    assert lines[0].endswith("CHECK") and "1 of 4 match" in lines[0]
    assert any(x.startswith("  B4 MOVE level (inputs: ^MOVE): within tolerance on 0% of 40 dates, mean gap 0.90") for x in lines)
    assert any(x.startswith("  B: no date with a value on both sides") for x in lines)
    assert any("E3" in x and "10 dates with a value here but not at home" in x for x in lines)
    assert reference.report(reference.gaps(ref, ref), {})[0].endswith("PASS")
