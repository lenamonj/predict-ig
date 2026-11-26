# Six-month IG score: model document

Owner: Jeff Lenamon. Written 2026-11-13. The model's results are in the generated report `research/09_six_month.md`; this document points to its tables instead of repeating them. Figures taken from the review are given with their section. The design document and the review behind it (`SIX_MONTH_REVIEW.md`) were removed from this repo on 2026-11-26 and are in the history of the home repository; where this document or a report under `research/` cites them, it cites those files. Data and terms: `docs/model/data_register.md`.

## 1. Purpose and use

The firm's multi-factor global model takes one score for USD investment grade credit: -1 (index spreads expected wider over six months), 0 (neutral), +1 (expected tighter). Funds tilt on it: +1 leads most funds to overweight IG, -1 to reduce exposure, 0 to hold position. Each portfolio manager sizes the tilt. Jeff submits the score and can change it on any day.

This model produces that score once a month, with the readings behind it. It is an input to Jeff's submission, not an automatic one: he may submit something else, and every such departure is logged with a reason.

The model does not size positions, forecast a spread level, or submit anything to the firm's systems.

## 2. The rule in full

Nothing in the rule is fitted, trained or optimized. There is no machine learning in it.

**Inputs.** 17 daily market series (Treasury yields, Moody's Baa and Aaa yields, the VIX and its 3-month version, the MOVE index, the federal funds rate, the S&P 500, the KBW Bank index and the Russell 2000). They are listed with their sources in the data register. No macroeconomic release and no revised series is used.

**Factors.** 20 factors in six themes. Each factor is a simple transform of its inputs, turned into a z-score against its own trailing 10 years (2,520 trading days, at least 1,260, capped at plus or minus 3) and multiplied by a fixed sign. Sign +1 means a high reading is pressure for wider spreads; sign -1 means a high reading is pressure for tighter spreads.

| Theme | Factor | Sign | Weight in theme |
|---|---|---|---|
| Valuation | A1 long Baa spread (Baa yield less 30-year Treasury), level | -1 | 3 |
| Volatility and stress | B1 VIX level | -1 | 1 |
| | B2 VIX 21-day change | +1 | 2 |
| | B3 VIX term structure, 3-month against 1-month | -1 | 2 |
| | B4 MOVE level | -1 | 1 |
| | B5 MOVE 21-day change (realized rate volatility before 2002) | +1 | 2 |
| Credit cross-reads | C1 Baa less Aaa, level | -1 | 1 |
| | C2 Baa less Aaa, 21-day change | +1 | 2 |
| Equity | D1 S&P 500 63-day return | -1 | 2 |
| | D2 S&P 500 drawdown from its 252-day high | +1 | 1 |
| | D3 banks against the S&P 500, 63 days | -1 | 1 |
| | D4 small caps against the S&P 500, 63 days | -1 | 1 |
| Rates | E1 10-year yield, 63-day change | -1 | 1 |
| | E2 2s10s slope, level | -1 | 1 |
| | E3 10-year real yield, 63-day change | +1 | 1 |
| | E4 10-year breakeven, 63-day change | -1 | 1 |
| | E6 policy path priced in (2-year yield less the policy rate) | +1 | 1 |
| Momentum | I1 long Baa spread, 21-day change | +1 | 2 |
| | I2 long Baa spread, 63-day change | +1 | 1 |
| | I3 long Baa spread, 50-day against 200-day average | +1 | 1 |

**Composite.** Each theme is the weighted average of its factors, standardized again against its own trailing 10 years. The composite is the plain average of the six themes. Above zero means net pressure for wider spreads.

**Score.** On the first trading day of each month the raw call is -1 if the composite is above zero and +1 otherwise. A score must stand for at least three monthly decision dates before it may change. The model never outputs 0.

**Timing of record.** The score for a decision date is computed from that date's closing values. It is taken to be in effect from the close of the next trading day.

**Data quality.** A reading is final for a date only when all 17 inputs have their value for that date. If the reading for a decision date is still incomplete three trading days later, the model makes no change that month, and the missing input is logged in `records/gate_log.csv`. That entry is permanent, so it is made only after a fresh download of every input has succeeded and still shows the input missing; every decision date left undecided is checked, not only the first. The reading stops, and nothing is logged or recorded, if a pull ends before a date whose reading is already recorded, or if any of the 20 factors has no value on the reading date. A Yahoo or FRED series that comes back with less history than before stops the pull.

**Override.** A 0, or any score other than the model's, is Jeff's decision. Each submission is logged in `records/score_log.csv` with its date, its reason, the model's score that day and whether it was an override.

**Cross-check.** Beside each score the reading shows a second, simpler rule that uses the index spread alone: -1 when the spread is tight against its own 10 years and has been widening for 63 days, +1 when it is wide and has been tightening, otherwise silent. It has no vote.

The configuration is `config/score.yaml`. Three tests in `tests/test_score_config.py` guard it. The first runs on every machine and fails if any factor, sign, weight, transform, z-score setting or derived column changes (a hash of the configuration, kept in `config/composite_pin.json`). The second fails if the composite differs, by a single value, from the one the evidence was built on; it reads the frozen snapshot through its hash check and is reported as skipped on a machine that does not hold the snapshot. The third checks the stored target history to the snapshot date against `config/target_pin.json`, and is skipped where the target store is absent or does not reach back to the first date of the evidence history (a store started on a new machine from FRED's newest three years). A skipped test means that control did not run on that machine.

## 3. The yardstick

The firm values calls that make money for clients, so the model is judged by the money its score makes while it stands. Per unit of tilt, in basis points of return, each trading day earns `score x (index OAS in bp x calendar days / 365 - 7.0 x change in index OAS in bp)`: the carry of the position less spread duration times the spread move. The index is the ICE BofA US Corporate Index OAS at home and will be the Bloomberg US Agg Corporate Index OAS (`LUACOAS Index`) at work. Spread duration is fixed at 7.0 until the index's own figure is available.

A hit rate is not used as the yardstick. The review showed that a call-level hit rate depends on how a rule exits: on simulated paths with nothing to forecast, valuation rules are "right" 51 to 56% of the time and trend rules 37 to 42% (the review, section 5). Position money has no such bias. Its no-skill reference is the model's own score path displaced in time by 12 months or more.

## 4. Development evidence

`research/09_six_month.md`, section "Development sample (1997-05 to 2019-12)":

- "First-of-month schedule": money a year, return to risk, worst drawdown, calls and the displaced-signal reference, for the model and four comparators (a permanent overweight, valuation alone, trend alone, valuation confirmed by trend).
- "Money a year by sub-period": 1997-2006, 2007-2009, 2010-2019, and all years outside 2007-2009.
- "Across the 21 decision-day phases": the same rule decided on every possible day of a 21-day cycle, mean and range.
- "The composite's calls": every call, its length, its money and whether the spread moved the called way.
- "Zero-delay money a year beside the review's figures": the repo's code against the independent calculations of the review.

The report is produced by `research/p9_six_month.py dev` from a frozen data snapshot whose file hashes are in `config/snapshot_manifest.json`. It needs no network and gives the same tables every time.

## 5. The second look

The development sample ends on 2019-12-31. The rule, the code and the configuration were committed before anything later was measured. One look at 2020-01-01 onward was then taken, with its pass mark written into the design beforehand: the build would stop if the model's money over that period, averaged over the 21 decision-day phases, were below zero.

The result is in the report under "Second look, 2020 to latest (scored once)", with the commit it was run from. The command refuses to run again.

This look can refute the model and cannot confirm it. The period holds about 13 independent six-month windows. It was not untouched: the composite was scored on it once before, at a 63-day horizon on a proxy spread, and the choice to leave out two themes was made with their statistics for this period in view.

## 6. What the model cannot do

- **It does not predict six-month direction with any proven accuracy.** At a fixed six-month horizon nothing tested separates from a coin flip with statistical confidence. 1997 to 2019 holds about 45 independent six-month windows (the review, sections 1 to 3).
- **Most of its edge over a permanent overweight was made in 2007 to 2009.** Outside those years it made about as much as a permanent overweight when averaged over all decision days (the review, section 11) and somewhat more on the first-of-month schedule (the report's sub-period table). In 2010 to 2019 it made less on both. It makes money against a neutral allocation in calm decades and protects in a crisis.
- **In calm, tight markets its valuation reading pushes toward -1,** and an underweight gives up carry. Its losing calls in the report's call tables are mostly of this kind.
- **It carries hindsight.** The factor signs were written with knowledge of the development sample, and two themes were dropped after their results were seen.
- **The decision day matters.** See the phase table for the range across the 21 possible days.
- **A fixed monthly decision and a three-month hold cannot follow a sudden reversal.** An override is the only faster exit, and it is logged.
- **The money measure is an approximation at home:** spread duration is fixed at 7.0, and there are no transaction costs, defaults or downgrades in it. Index spreads are evaluated prices, so daily figures are smoother than tradable prices; return to risk is therefore computed on monthly P&L.
- **The model's own spread inputs are the Moody's long Baa spread, not the index OAS.** The two disagree on six-month direction in roughly one month in six.
- **Reports of the earlier models** (removed from this repo on 2026-11-26) quote block-bootstrap intervals that the review found too narrow. They are not used here.
- **Whether a decision is skipped depends on the pulls.** A decision date is skipped when an input has not arrived three trading days later, as seen by the run that checks it. The skip is confirmed on a fresh download before it is logged, but to that extent the model-only record is not purely mechanical.
- **At home the timing of record is tight.** FRED posts some of a day's values after the next day's close, so at home the reading for a date can be complete only after the moment at which the model-only record takes the position. With same-evening data at work the one-day delay is achievable. The report's five-day delay column bounds the cost: 414 against 436bp a year on the first-of-month schedule.
- **Two of the 17 inputs are fall-backs** (`DFF` before `EFFR` begins, `DGS20` if the 30-year yield stops), but both count toward a complete reading, so a late fall-back can hold up a decision.
- **The data pin is byte-exact.** It belongs to the frozen snapshot and to the library versions pinned in `pyproject.toml` and `uv.lock`; a different numpy or pandas build could change the last digits and would need a deliberate new pin.
## 7. Monitoring

- **Daily reading** (`scripts/score_today.py`): the date the reading is for, when each input and the target were last observed, any note from a data provider (a failed download served from cache is named), the composite and theme readings, the raw call, the model score and when it began, the next decision date, the cross-check, what was last submitted, the forward record and any tripwire.
- **Run history** (`runs/score_history.parquet`): one row per date, written once, never rewritten.
- **Two records from the freeze date in `config/score.yaml`:** model-only (the rule applied mechanically) and as-submitted (what Jeff sent). Both are measured with the yardstick in section 3.
- **Shadow schedule, no vote.** From 2026-11-24 the daily reading also shows the same composite decided on every trading day with a 63-trading-day hold (challenger c5 in section 11), with its money since that date beside the model's over the same days. It was rejected on the development sample and is tracked only to gather evidence. It never changes the model score, the tripwires or the records.
- **Three tripwires.** Each calls for a written review by Jeff. None changes the score. The daily script logs a tripwire in `records/tripwire_log.csv` when it starts firing and again when it stops, each with the reading date.
  1. The standing model call, measured from its own start, has lost more than the threshold in `config/score.yaml` (`tripwire_call_loss_bp`, the 5th percentile of development call outcomes).
  2. Model-only money over the trailing 24 months is below the 5th percentile of the same 24 months under the displaced signal. Silent until the forward record is 24 months long.
  3. The cross-check has pointed the other way on three decision dates running.

## 8. Change control

- One change at a time. Before any run: write down what is being changed, why, and the result that would reject it.
- Never search the hold, the decision day, the trend window or the factor list. They were fixed before measurement.
- Every configuration tried is recorded, including the ones that fail.
- A change to the composite must be deliberate: the identity test in `tests/test_score_config.py` has to be changed in the same commit, with the reason.
- The second look is spent. A changed model has no clean sample left except the forward record.

## 9. Data

`docs/model/data_register.md` lists every series, its provider, what the model uses it for and where it is stored.

## 10. Open items before use at work

From the design, section 7. None can be done from home.

1. Confirm the Bloomberg US Agg Corporate Index OAS series (`LUACOAS Index`): its unit, its first date and the date daily values begin.
2. Check that money measured on the Bloomberg index agrees with money measured on the ICE index over their overlap (within 20%, monthly changes correlated at 0.95 or more).
3. Give each of the 17 inputs a source confirmed on the terminal.
4. Check that the composite built from work-machine inputs has the same sign as the home composite on at least 97% of monthly decision dates.
5. Replace the fixed spread duration with the index's own figure if it is available.

`scripts/transfer_check.py` makes checks 2 and 4 on any machine against what is committed in `research/09_six_month.md`: the score on every monthly decision date against the report's calls, and money a year over the development sample against 436 and 344. At home on 2026-11-25, from live inputs and without the frozen snapshot, it gave the committed call on 355 of 355 monthly decision dates and 436 and 344. The steps for the work machine are in `docs/work_machine_handoff.md`.

## 11. Challengers tested and rejected

On 2026-11-24 five changes to the model were tested on the development sample, each with its definition and its rejection rule written and committed before it was run. All five were rejected, and the model is unchanged. A sixth, a neutral zone, was tested the same way on 2026-11-26 and not adopted. Each report states the rule it was judged by. Candidate factors from Bloomberg and FRED data (six blocks) are defined, with their rejection rule, in `config/bloomberg.yaml` and `copilot-implement.md`; none has been tested.

| Challenger | What changed | Result against the frozen rule (money a year, mean over the 21 decision-day phases) | Report |
|---|---|---|---|
| c1 | Valuation counted only when spreads are cheap | 353 against 344; the gain is carry from being long more often, not timing (difference test p 0.55); 287 against 334 on 2020 onward | `research/10_challenger.md`, `research/12_news.md` |
| c2 | c1 with fitted, sign-constrained, shrunk theme weights | 309 against 344 | `research/10_challenger.md` |
| c3 | Nine ICE-based factors switched on | 339 against 344 | `research/11_ice_factors.md` |
| c4 | A seventh theme from two news indices | 307 against 344; difference test p 0.85 | `research/12_news.md` |
| c5 | Decisions on every trading day with a 63-trading-day hold | 454 against 344, 2.34 changes a year against 1.96; position difference test p 0.16, above the 0.05 the rule required. Tracked forward as a shadow with no vote from 2026-11-24 | `research/13_schedule.md` |
| b6 (2026-11-26) | Candidate block: a credit cycle theme from two FRED series, bank lending standards (6-month change) and jobless claims (13-week change) | 311 against 344; outside 2007 to 2009 110 against 135; difference test p 0.83; kept 95% of the 2007 to 2009 money. Rejected. Jobless claims are revised after publication | `research/14_bloomberg.md`, definitions in `config/bloomberg.yaml` |
| c6 (2026-11-26) | A neutral zone: 0 while the composite is inside an entry threshold, tried at 0.25, 0.40, 0.55 and 0.80 (0.5 to 1.5 of the composite's standard deviations), back to 0 at half of it | 230, 135, 149 and 170 against 344; return to risk 0.53, 0.36, 0.40 and 0.53 against 0.69; none better on more than 4 of the 21 decision days. No neutral zone | `research/15_neutral_zone.md`, design `docs/model/neutral_zone_design.md` |

The difference test (`ig_oas/backtest/challenger_eval.py`) compares the position by which a challenger differs from the frozen rule with the same position displaced in time. It gives no credit for being long more often.

These runs add to the count of looks at the development sample. No look at 2020 onward was taken for c2, c3, c4 or c5.
