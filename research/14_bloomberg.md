# Candidate blocks from Bloomberg and FRED data: evidence

Each block is tested once, on the development sample only, under the rule in `config/bloomberg.yaml`. A pass puts the block to Jeff; it does not join the model by passing.

## Block b6: Credit cycle

- Written by `research/p14_bloomberg.py dev b6` at commit `504773e` on 2026-11-26.
- Development sample, outcomes to 2019-12-31; money measured on `BAMLC0A0CM`; same yardstick, hold and timing of record as `research/09_six_month.md`.
- Model panel from the frozen snapshot. Harness check: the frozen composite gives 344bp a year over the phases and 436bp on the first-of-month schedule (committed 344 and 436).
- First reading of each factor: G1 1995-11, G2 1991-03.
- Candidate blocks run before this one: 0. Six earlier challengers were scored on this sample (five on 2026-11-24, the neutral zone on 2026-11-26). In sample for every existing factor and sign; not a blind test.
- REVISED INPUT: FRED_CLAIMS is used at its latest published values. They were changed after first publication, so part of what this block read was not known at the time.
- Factors: G1 Bank lending standards (6-month change) (theme G, sign +1, weight 1); G2 Jobless claims trend (13-week change) (theme G, sign +1, weight 1). Nothing fitted.

### Verdict

| condition                              | block against the frozen composite   | met   |
|:---------------------------------------|:-------------------------------------|:------|
| 1. whole window, phase mean above      | 311 against 344                      | no    |
| 2. difference test, p at or below 0.05 | p = 0.832                            | no    |
| 3. outside 2007-2009, phase mean above | 110 against 135                      | no    |
| 4. 2007-2009, at least 75%             | 1,632 against 1,718 (95%)            | yes   |

Verdict: `REJECTED`

### The difference test

Money of the score difference (block less frozen composite), mean over the phases, against the same path displaced in time.

| money a year against the frozen composite   | displaced paths, mean (sd)   | p     | shifts   | decision dates where the score differs   |
|:--------------------------------------------|:-----------------------------|:------|:---------|:-----------------------------------------|
| -33                                         | +3 (44)                      | 0.832 | 249      | 11%                                      |

The block is above the frozen composite in 7 of 21 phases (for information).
