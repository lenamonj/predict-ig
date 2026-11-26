# Neutral zone: evidence

Written by `research/p15_neutral_zone.py dev` at commit `cd10964` on 2026-11-26. Design and the rule that picks a threshold: `docs/model/neutral_zone_design.md`, fixed before this run.

- Development sample, outcomes to 2019-12-31; same snapshot, target, yardstick, hold and timing of record as `research/09_six_month.md`. Nothing from 2020 onward was read.
- Harness check: the frozen composite gives 344bp a year over the phases and 436bp on the first-of-month schedule, as in the 09 report.
- Each band: -1 above +enter, +1 below -enter, back to 0 inside 0.5 of the entry threshold; any change of state stands for 3 decision dates.
- Entry thresholds tried: 0.25, 0.4, 0.55, 0.8 on the composite (standard deviation 0.55 on this sample). All are reported.
- In sample for every factor and sign. Sixth look at this sample.

## Verdict

No threshold qualifies. `NO NEUTRAL ZONE`

A threshold qualifies when its return to risk is above the frozen rule's in at least 16 of 21 phases, it keeps at least 75% of the frozen rule's 2007-2009 money, and it made at least 20 calls. The qualifying threshold with the highest return to risk is chosen.

|            | return to risk above in enough phases   | keeps the 2007-2009 money   | enough calls   | qualifies   |
|:-----------|:----------------------------------------|:----------------------------|:---------------|:------------|
| enter 0.25 | no                                      | yes                         | yes            | no          |
| enter 0.40 | no                                      | no                          | yes            | no          |
| enter 0.55 | no                                      | no                          | yes            | no          |
| enter 0.80 | no                                      | no                          | no             | no          |

## Mean over the 21 decision-day phases (timing of record)

| rule        | money a year   | return to risk   | worst drawdown   | money a year, 2007-2009   | money a year, outside 2007-2009   | days at 0   | changes a year   | calls   | calls that made money   | phases with return to risk above   | phases with money above   |
|:------------|:---------------|:-----------------|:-----------------|:--------------------------|:----------------------------------|:------------|:-----------------|:--------|:------------------------|:-----------------------------------|:--------------------------|
| frozen rule | 344            | 0.69             | -1,070           | 1,718                     | 135                               | 0%          | 1.96             | 45.4    | 55%                     |                                    |                           |
| enter 0.25  | 230            | 0.53             | -1,223           | 1,305                     | 66                                | 33%         | 2.50             | 35.1    | 50%                     | 0                                  | 0                         |
| enter 0.40  | 135            | 0.36             | -1,363           | 854                       | 26                                | 46%         | 2.25             | 28.2    | 43%                     | 0                                  | 0                         |
| enter 0.55  | 149            | 0.40             | -1,306           | 869                       | 39                                | 59%         | 1.88             | 22.8    | 48%                     | 2                                  | 0                         |
| enter 0.80  | 170            | 0.53             | -682             | 921                       | 56                                | 75%         | 1.34             | 15.4    | 59%                     | 4                                  | 0                         |

## First-of-month schedule (for information)

|             | money a year   | return to risk   | worst drawdown   | money a year, 2007-2009   | money a year, outside 2007-2009   | days at 0   | changes a year   | calls   | calls that made money   |
|:------------|:---------------|:-----------------|:-----------------|:--------------------------|:----------------------------------|:------------|:-----------------|:--------|:------------------------|
| frozen rule | 436            | 0.86             | -680             | 2,032                     | 193                               | 0%          | 1.90             | 44.0    | 59%                     |
| enter 0.25  | 281            | 0.70             | -946             | 1,425                     | 107                               | 36%         | 2.60             | 35.0    | 57%                     |
| enter 0.40  | 134            | 0.36             | -1,741           | 602                       | 63                                | 51%         | 2.16             | 26.0    | 50%                     |
| enter 0.55  | 120            | 0.33             | -1,741           | 602                       | 47                                | 59%         | 1.90             | 23.0    | 48%                     |
| enter 0.80  | 151            | 0.49             | -474             | 815                       | 50                                | 72%         | 1.59             | 18.0    | 56%                     |
