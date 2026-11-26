<div align="center">

# predict-ig

[![Python](https://img.shields.io/badge/Python-3.13-1C7A57?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/downloads/)
[![Platform](https://img.shields.io/badge/Platform-Windows-0EA5E9?style=for-the-badge&logo=windows&logoColor=white)](#setup)
[![Data](https://img.shields.io/badge/Data-FRED%20%7C%20Bloomberg%20BLPAPI-123D2F?style=for-the-badge)](docs/model/data_register.md)
[![Tests](https://img.shields.io/badge/Tests-pytest-22C55E?style=for-the-badge&logo=pytest&logoColor=white)](#tests)
[![Notebook](https://img.shields.io/badge/Report-Jupyter-F37626?style=for-the-badge&logo=jupyter&logoColor=white)](notebook/IG_score_details.ipynb)

**[The Model](#the-model)** &nbsp;&middot;&nbsp; **[Factors](#factors)** &nbsp;&middot;&nbsp; **[Track Record](#track-record)** &nbsp;&middot;&nbsp; **[Forward Record](#forward-record)** &nbsp;&middot;&nbsp; **[Setup](#setup)** &nbsp;&middot;&nbsp; **[Usage](#usage)** &nbsp;&middot;&nbsp; **[Layout](#layout)**

## A market-based score for the direction of US investment grade credit spreads over the next six months

</div>

<br>

Each day the model reads 17 market series (Treasury yields, corporate bond yields, equity and rate volatility, equity indices), turns them into 20 factors in six themes, scores how hard each one is pushing spreads wider or tighter relative to its own 10-year history, and rolls them into one composite. Once a month the sign of the composite sets the call:

| Score | Meaning |
|---|---|
| **+1** | Index spreads expected tighter over the next 6 months (overweight IG credit) |
| **-1** | Index spreads expected wider over the next 6 months (underweight IG credit) |
| **0** | Not a model output. Neutral is the portfolio manager's override, logged with a reason |

The call is about the option-adjusted spread (OAS) of the US investment grade corporate index. It is measured on the ICE BofA US Corporate Index today, and on the Bloomberg US Agg Corporate Index (`LUACOAS Index`) on a machine with a terminal.

**Nothing in the model is fitted, trained or optimized.** It is a fixed rule on market prices, small enough to check by hand.

<p align="center">
  <img src="assets/readme/call-vs-index.png" alt="The index OAS since 1997 above the composite, with the model's call shaded behind both" width="100%">
</p>

## The Model

**Market prices only.** Every input is a daily yield, spread, index level or volatility index. There is no economic release, no survey and no revised series, so a past reading is what the model would have said on that day.

**Scoring pipeline.**

1. **Factor z.** Each factor is a simple transform of its inputs (a level, a 1-month or 3-month change, a ratio), standardized against its own trailing 10 years (5-year minimum) and capped at +/-3.
2. **Pressure.** The z is signed so that positive pressure means wider spreads: `pressure = sign * z`. Signs come from economic priors, not from a fit, though they were set by someone who knew this history.
3. **Themes.** Factor pressures are averaged by weight into six themes, and each theme is standardized again against its own 10 years so that no theme dominates through volatility alone.
4. **Composite.** The plain average of the six theme scores. Above zero is net pressure for wider spreads.
5. **Decision.** On the first trading day of each month the call is -1 if the composite is above zero and +1 otherwise. A call must stand for three monthly decisions before it can change, and it takes effect at the close of the next trading day.

**Two readings of every stress measure.** A level is read as valuation: a wide spread or a high VIX is stress already priced, which leans tighter. A change is read as momentum: a spread that is widening or a VIX that is rising leans wider. The model turns cautious when stress builds from a calm base and constructive when stress is high but no longer rising.

**Explainability.** The composite splits exactly into one term per theme, and into one term per factor plus a constant, so every call traces back to what is driving it. [Where the factors stand](#where-the-factors-stand) shows it.

## Factors

Each factor asks one question about the market. The answer is compared with that factor's own last 10 years, so "low", "high", "risen" and "fallen" always mean against its own history. The table says when each factor votes for **wider** spreads; the opposite reading votes for tighter. The code is how each factor is labelled on the charts below: its letter is the theme.

| Code | Factor | Theme | What it measures | Votes for wider spreads when |
|:---:|---|---|---|---|
| **A1** | Spread level | Valuation | Baa corporate yield less the 30-year Treasury yield | Spreads are tight |
| **B1** | VIX level | Volatility and stress | Expected S&P 500 volatility | The VIX is low |
| **B2** | VIX change | Volatility and stress | The VIX against a month ago | The VIX has risen |
| **B3** | VIX curve | Volatility and stress | 3-month VIX less the 1-month VIX | The curve is flat or inverted |
| **B4** | MOVE level | Volatility and stress | Expected Treasury volatility | The MOVE is low |
| **B5** | MOVE change | Volatility and stress | The MOVE against a month ago | The MOVE has risen |
| **C1** | Quality spread level | Credit cross-reads | Baa yield less Aaa yield | The gap is narrow |
| **C2** | Quality spread change | Credit cross-reads | That gap against a month ago | The gap has widened |
| **D1** | S&P 500 return | Equity | 3-month return | Stocks have fallen |
| **D2** | S&P 500 drawdown | Equity | Distance below the 1-year high | Stocks are well off their high |
| **D3** | Banks against the market | Equity | KBW Bank index against the S&P 500 over 3 months | Banks are lagging |
| **D4** | Small caps against the market | Equity | Russell 2000 against the S&P 500 over 3 months | Small caps are lagging |
| **E1** | 10-year yield change | Rates | The 10-year Treasury yield against 3 months ago | Yields have fallen |
| **E2** | Curve slope | Rates | 10-year yield less the 2-year yield | The curve is flat or inverted |
| **E3** | Real yield change | Rates | The 10-year inflation-indexed yield against 3 months ago | Real yields have risen |
| **E4** | Breakeven change | Rates | 10-year breakeven inflation against 3 months ago | Breakevens have fallen |
| **E6** | Policy priced in | Rates | 2-year yield less the federal funds rate | The market is pricing hikes |
| **I1** | Spread 1-month move | Momentum | The Baa spread against a month ago | Spreads have widened |
| **I2** | Spread 3-month move | Momentum | The Baa spread against 3 months ago | Spreads have widened |
| **I3** | Spread trend | Momentum | Its 50-day average against its 200-day average | The 50-day is above the 200-day |

**How the votes are counted.**

- Each factor's vote is sized by how unusual its reading is: a reading two standard deviations from its 10-year norm counts twice as much as a reading one away.
- Factors are averaged inside their theme, and the six themes count equally, so five volatility factors do not outvote one valuation factor.
- The average of the six themes is the composite. Above zero, the votes for wider spreads have it.

Exact definitions, signs and weights are in [`config/factors.yaml`](config/factors.yaml), and section 8 of the notebook explains each factor in plain words.

### Where the factors stand

The composite taken apart, as of the date in each chart. A bar is what a theme or a factor adds to the composite today: red pushes toward wider spreads, green toward tighter. The black diamond is the same item three months earlier, so a bar far from its diamond is where the picture has changed.

**By theme.** Six bars that add up to the composite exactly.

<p align="center">
  <img src="assets/readme/theme-drivers.png" alt="The composite split into its six themes, with each theme three months earlier" width="840">
</p>

**By factor.** The same composite, one bar for each of the 20 factors, largest push first, labelled with its code and name from the table above.

<p align="center">
  <img src="assets/readme/factor-drivers.png" alt="The composite split into its 20 factors, with each factor three months earlier" width="840">
</p>

The notebook draws both charts live for the current date. The images here are made by `scripts\readme_charts.py`.

**Data sources.** On a machine with a Bloomberg terminal, every input comes from Bloomberg through BLPAPI. Without one, 13 series come from [FRED](https://fred.stlouisfed.org/) and the four index series (S&P 500, Russell 2000, KBW Bank, MOVE) from Yahoo Finance, all free. One setting, `input_source` in `config/settings.yaml`, chooses the route. Each series is listed with its use in [`docs/model/data_register.md`](docs/model/data_register.md).

## Track Record

**This is an in-sample record with one later check. It is not proof.** The rule fits no parameters, but its factors and signs were chosen by someone who knew 1997 to 2019. The rule, the code and the configuration were then frozen, and 2020 onward was scored exactly once.

The yardstick is money, not a hit rate: basis points of return a year per unit of tilt, where a +1 earns the index carry less 7.0 times the change in index OAS, and a -1 earns the opposite.

| | 1997 to 2019: model | Always +1 | Spread trend alone | 2020 to 2026-11: model | Always +1 | Spread trend alone |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Money a year, bp | 436 | 144 | 290 | 394 | 120 | 72 |
| Same rule on each of the 21 possible decision days, mean (range) | 344 (256 to 434) | 144 | 256 (198 to 337) | 334 (157 to 493) | 120 | -180 (-471 to 44) |
| Return to risk | 0.86 | 0.27 | 0.56 | 0.68 | 0.21 | 0.13 |
| Worst drawdown, bp | -680 | -3,566 | -1,402 | -1,317 | -2,089 | -1,790 |
| Calls | 44 | | 49 | 14 | | 18 |
| Calls that made money | 59% | | 45% | 71% | | 44% |
| Score changes a year | 1.90 | 0 | 2.12 | 1.90 | 0 | 2.48 |
| Same calls made at other dates, share that did as well | 0% | | 1% | 3% | | 36% |

- **Always +1** is a permanent overweight. **Spread trend alone** is the index's own 63-day spread trend under the same monthly decision and hold, so the comparison is like for like.
- Rows without a range are on the schedule of record, the first trading day of each month. The full tables are in [`research/09_six_month.md`](research/09_six_month.md).
- **Same calls made at other dates** shifts the model's own score path in time by a year or more. It is the no-skill reference: the same number and length of calls with the timing removed.

**How to read it.**

- **Most of the edge over a permanent overweight was made in one crisis.** In 2007 to 2009 the model made 2,032bp a year against 52. Outside those years, averaged over all decision days, it made 135 against 158: less than simply staying overweight.
- **It protects more than it predicts.** At a fixed six-month horizon nothing in the model separates from a coin flip with statistical confidence. 1997 to 2019 holds only about 45 independent six-month windows.
- **Calm, tight markets cost it carry.** Its valuation reading leans toward -1 when spreads are tight. In 2010 to 2019 it made 129bp a year against 213 for a permanent overweight.
- **The decision day matters.** Deciding on a different day of the month moves the result from 256 to 434bp a year. The first trading day happens to be a favorable draw.
- **The later check can refute the model, not confirm it.** 2020 onward holds about 13 independent six-month windows, and the model passed. That is what one look can show.

**Known limits.**

- **It carries hindsight.** The signs were written with the history in view, and two themes were left out after their results were seen.
- **The money measure is an approximation.** Spread duration is fixed at 7.0, and there are no transaction costs, defaults or downgrades in it. Index spreads are evaluated prices, so return to risk is computed on monthly money.
- **The model's own spread input is not the index.** It reads the Moody's long Baa spread, which disagrees with the index OAS on six-month direction in roughly one month in six.
- **A monthly decision with a three-month hold cannot follow a sudden reversal.** An override is the only faster exit, and it is logged.

## Forward Record

The rule, the factor list and the configuration were frozen on 2026-11-13 and are pinned by hash ([`config/composite_pin.json`](config/composite_pin.json), checked by `tests/test_score_config.py`). Real out-of-sample evidence starts there.

- **Two records run from that date:** the model's score applied mechanically, and beside it the score that was actually submitted.
- **Three tripwires call for a written review** and never change the score: a standing call that has lost more than 233bp, two years of money in the bottom 5% of the no-skill reference, and an index-only cross-check that has disagreed on three decisions running.
- **A change to the rule restarts the record.** Proposed changes are tested one at a time against the frozen model, on 1997 to 2019 only, under a pass rule written before the run. The process and its results are in [`docs/model/model_document.md`](docs/model/model_document.md).

## Setup

Windows, PowerShell, with [uv](https://docs.astral.sh/uv/). One command builds the environment.

**1. Prerequisites**

- uv. Confirm with `uv --version`.
- Python 3.12 or 3.13. uv uses the one it finds, or downloads one. The model was built on 3.13 and the full test suite passes on both.
- A free [FRED API key](https://fred.stlouisfed.org/docs/api/api_key.html).

**2. Download the code**

On the GitHub page click **Code**, then **Download ZIP**. Extract it to a short local path, for example `C:\ig`, and open PowerShell in the folder that holds `pyproject.toml`.

**3. Install**

```powershell
uv sync
```

It creates `.venv` and installs the exact versions recorded in `uv.lock`, in about half a minute. Every later command runs Python from that environment by its full path, so nothing needs to be activated.

**4. Check the install**

```powershell
.venv\Scripts\python.exe -m pytest -rs
```

Expect `195 passed, 7 skipped`. The skipped tests are controls that need the research data set or a key, and each one says so.

**5. Add your FRED key**

```powershell
Copy-Item .env.example .env
notepad .env
```

Put the key after `FRED_API_KEY=`, save and close.

**6. First reading**

```powershell
.venv\Scripts\python.exe scripts\score_today.py
```

It downloads the 17 inputs (under a minute) and prints the reading. Its main lines:

```text
Reading for 2026-11-23, the latest date with every input in
composite +0.92 (above zero = pressure for wider spreads), raw call -1
theme z: A +0.51, B +0.91, C +0.82, D +1.17, E +0.91, I +1.17
model score -1 since 2026-08-03; next decision 2026-12-01, a change is allowed
cross-check silent (index-only valuation and trend; no vote)
tripwires: none
```

Without uv, `py -3.13 -m venv .venv` followed by `.venv\Scripts\python.exe -m pip install -e .` installs the same pinned packages. A step by step version with the expected output of every command is in [`docs/work_machine_handoff.md`](docs/work_machine_handoff.md).

## Usage

**Daily reading.** `scripts\score_today.py`, as above. It records one row per date in `runs\score_history.parquet` and never rewrites one.

**The report.** [`notebook/IG_score_details.ipynb`](notebook/IG_score_details.ipynb) takes the current reading apart with the model's own code. Open it in Jupyter and Run All, or export it to one HTML file:

```powershell
.venv\Scripts\jupyter-lab.exe notebook\IG_score_details.ipynb
.venv\Scripts\jupyter-nbconvert.exe --to html --execute notebook\IG_score_details.ipynb --output-dir runs --output IG_score_details.html
```

| Section | Shows |
|---|---|
| 1. Today's call | The score, the composite behind it, the next decision date and the forward record |
| 2. The call against the index OAS | The index spread with the model's call shaded |
| 3. What is driving the call | The composite split by theme and by factor, each beside its value three months ago |
| 4. Where the composite sits | Its history, today's position, and what the index did after similar readings |
| 5. Full scorecard | Every factor: value, z-score, sign, pressure and weight |
| 6. Track record | Money against the simple alternatives, by year, and how much to believe it |
| 7. The rule at work | Each monthly decision, each call and the cross-check |
| 8. Reference | A plain-words guide to every factor, the inputs and an arithmetic check of the composite |
| 9. Candidate factors | New series from Bloomberg and FRED, scored the same way, with no vote |
| 10. Neutral zone | Why the model has no zero zone around a weak composite |

The notebook reads and computes; it records nothing. It is committed without outputs.

**Log a submitted score.**

```powershell
.venv\Scripts\python.exe scripts\submit_score.py -1 --reason "why"
```

**Check a new machine or a new data source.** Compares the model built from this machine's inputs with the committed calls, with the reference readings of all 20 factors, and with the committed money figures. A wrong input shows up by name.

```powershell
.venv\Scripts\python.exe scripts\transfer_check.py
```

**Bloomberg.** On a machine with a terminal, [`copilot-implement.md`](copilot-implement.md) covers the rest: a pull that cannot run past the terminal's daily limits (`scripts\bbg_pull.py`), the Bloomberg index as the target, Bloomberg sources for the 17 inputs, and the candidate factors. With `input_source: bloomberg` in `config/settings.yaml` the model reads only Bloomberg files: nothing is pulled from Yahoo Finance, and the Yahoo code refuses to run.

## Tests

```powershell
.venv\Scripts\python.exe -m pytest -rs
```

No test uses the network. A fresh copy gives 195 passed and 7 skipped; with the research data set present all 202 run.

## Layout

| Path | Contents |
|---|---|
| `config/` | `score.yaml` (the rule), `factors.yaml` (factors, signs, weights), `series_map.yaml` (the 17 inputs), `settings.yaml` (windows and data source), the hash pins, `reference_readings.csv` (the model's readings on every monthly decision date), `factor_labels.yaml`, `bloomberg.yaml` (Bloomberg series, pull budget, candidate factors) |
| `ig_oas/data/` | FRED and Yahoo Finance clients with caching, the point-in-time panel, the append-only target store, the Bloomberg file store and pull plan |
| `ig_oas/features/`, `ig_oas/scoring/` | Factor transforms and rolling z-scores; pressure, themes and the composite |
| `ig_oas/models/` | The composite model, the monthly decision and hold, the index-only cross-check |
| `ig_oas/backtest/` | The money yardstick, the evidence tables, the forward record, and the tests a proposed change must pass |
| `ig_oas/reading.py`, `daily.py`, `records.py` | The daily reading, the pull behind it and its logs |
| `ig_oas/report.py`, `explain.py`, `candidates.py` | Charts and tables used by the notebook; the candidate factors |
| `scripts/` | Daily reading, score submission, transfer check, target import, Bloomberg pull, README charts |
| `pyproject.toml`, `uv.lock` | The pinned packages and the exact versions of everything they depend on |
| `notebook/` | The model report |
| `research/` | The evidence reports and the scripts that wrote them |
| `docs/model/` | [`model_document.md`](docs/model/model_document.md) (the rule in full, the evidence, the limits, monitoring) and [`data_register.md`](docs/model/data_register.md) (every input) |
| `tests/` | Unit and integration tests |

<br>

> **Disclaimer.** This is a research model built on public data. Backtest results are hypothetical. Nothing here is investment advice.
