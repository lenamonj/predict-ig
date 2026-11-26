# Six-month IG score: evidence

Written by `research/p9_six_month.py dev`. Design: `docs/superpowers/specs/2026-11-13-six-month-score-design.md`.

- Snapshot `2026-11-08`, panel sha256 `603f57165ea4c9ad60d01858f6be3765092b8e55b76406db516ef350c9c605ae`.
- Target `BAMLC0A0CM` from the target store, last date used 2019-12-31, on the panel's trading calendar.
- Money per unit of tilt in bp of return: carry by calendar days less 7.0 times the OAS change.
- Hold 3 decision dates; timing of record: the score takes effect 1 trading day after the decision date.

## Development sample (1997-05 to 2019-12)

- Outcomes end on or before 2019-12-31. Nothing later is loaded.
- 5th percentile of the composite's call money, all 21 phases pooled: -233bp (the call-loss tripwire).
- Reproduction of the review at zero delay, composite, mean over 21 phases: money a year: got 356.48, review 366, difference -3%; return to risk: got 0.71, review 0.73, difference -2%; mean worst drawdown: got -1036.94, review -1017, difference +2%. Verdict: PASS.

### First-of-month schedule

Money is bp of return a year per unit of tilt. Columns without a delay use the timing of record. Displaced signal: the same score path shifted in time by 12 months or more; the last column is the share of shifts that made at least as much.

|           | money a year   | return to risk   | worst drawdown   | money a year, delay 0   | money a year, delay 5   | changes a year   | calls   | calls that made money   | mean call   | worst call   | best call   | displaced signal, mean   | displaced signal, sd   | displaced at or above   |
|:----------|:---------------|:-----------------|:-----------------|:------------------------|:------------------------|:-----------------|:--------|:------------------------|:------------|:-------------|:------------|:-------------------------|:-----------------------|:------------------------|
| composite | 436            | 0.86             | -680             | 440                     | 414                     | 1.90             | 44      | 59%                     | 225         | -388         | 3,470       | -17                      | 128                    | 0%                      |
| always +1 | 144            | 0.27             | -3,566           | 144                     | 144                     | 0.00             | 1       | 100%                    | 3,257       | 3,257        | 3,257       | 144                      | 0                      | 100%                    |
| valuation | 137            | 0.26             | -2,870           | 125                     | 143                     | 0.71             | 17      | 82%                     | 182         | -220         | 1,083       | -6                       | 166                    | 19%                     |
| trend     | 290            | 0.56             | -1,402           | 298                     | 251                     | 2.12             | 49      | 45%                     | 134         | -418         | 2,662       | 7                        | 122                    | 1%                      |
| gate      | 195            | 0.60             | -871             | 192                     | 177                     | 2.34             | 27      | 41%                     | 164         | -418         | 2,745       | -3                       | 95                     | 1%                      |

### Money a year by sub-period (timing of record)

|           | 1997-2006   | 2007-2009   | 2010-2019   | outside 2007-2009   |
|:----------|:------------|:------------|:------------|:--------------------|
| composite | 259         | 2,032       | 129         | 193                 |
| always +1 | 101         | 52          | 213         | 158                 |
| valuation | -20         | 494         | 181         | 82                  |
| trend     | 129         | 1,472       | 92          | 110                 |
| gate      | 57          | 983         | 92          | 75                  |

### Across the 21 decision-day phases: mean (minimum to maximum)

|           | money a year     | return to risk      | worst drawdown            | money a year, delay 0   | return to risk, delay 0   | worst drawdown, delay 0   | changes a year      | worst call             |
|:----------|:-----------------|:--------------------|:--------------------------|:------------------------|:--------------------------|:--------------------------|:--------------------|:-----------------------|
| composite | 344 (256 to 434) | 0.69 (0.49 to 0.89) | -1,070 (-1,402 to -718)   | 356 (271 to 448)        | 0.71 (0.52 to 0.91)       | -1,037 (-1,385 to -603)   | 1.96 (1.90 to 2.16) | -399 (-553 to -225)    |
| always +1 | 144 (144 to 144) | 0.27 (0.27 to 0.27) | -3,566 (-3,566 to -3,566) | 144 (144 to 144)        | 0.27 (0.27 to 0.27)       | -3,566 (-3,566 to -3,566) | 0.00 (0.00 to 0.00) | 3,257 (3,257 to 3,257) |
| valuation | 94 (54 to 143)   | 0.18 (0.10 to 0.27) | -3,142 (-3,484 to -2,856) | 89 (45 to 132)          | 0.17 (0.09 to 0.25)       | -3,151 (-3,492 to -2,870) | 0.68 (0.53 to 0.79) | -433 (-604 to -233)    |
| trend     | 256 (198 to 337) | 0.51 (0.37 to 0.65) | -1,529 (-1,928 to -1,046) | 267 (208 to 337)        | 0.53 (0.40 to 0.65)       | -1,498 (-1,928 to -1,019) | 2.03 (1.94 to 2.12) | -801 (-1,258 to -401)  |
| gate      | 159 (131 to 216) | 0.47 (0.36 to 0.64) | -1,180 (-1,639 to -813)   | 163 (140 to 220)        | 0.48 (0.37 to 0.65)       | -1,127 (-1,616 to -768)   | 2.27 (2.12 to 2.38) | -797 (-1,258 to -401)  |

### The composite's calls (first-of-month schedule, timing of record)

Money in bp of return per unit of tilt over the life of the call.

| start      | end        | score   | months   | money   | OAS change, bp   | direction right   |
|:-----------|:-----------|:--------|:---------|:--------|:-----------------|:------------------|
| 1997-05-01 | 1997-08-01 | -1      | 3.05     | -36     | -3               | no                |
| 1997-08-01 | 1997-11-03 | 1       | 3.10     | -70     | 12               | no                |
| 1997-11-03 | 1998-03-02 | -1      | 3.81     | 18      | 6                | yes               |
| 1998-03-02 | 1998-08-03 | 1       | 5.10     | -18     | 7                | no                |
| 1998-08-03 | 1998-11-02 | -1      | 3.05     | 432     | 66               | yes               |
| 1998-11-02 | 2000-03-01 | 1       | 15.90    | 267     | -16              | yes               |
| 2000-03-01 | 2000-06-01 | -1      | 3.05     | 291     | 47               | yes               |
| 2000-06-01 | 2001-01-02 | 1       | 7.05     | -63     | 24               | no                |
| 2001-01-02 | 2001-04-02 | -1      | 2.95     | -199    | -22              | no                |
| 2001-04-02 | 2001-09-04 | 1       | 5.10     | 242     | -25              | yes               |
| 2001-09-04 | 2001-12-03 | -1      | 2.81     | 88      | 19               | yes               |
| 2001-12-03 | 2002-07-01 | 1       | 6.86     | -12     | 16               | no                |
| 2002-07-01 | 2002-10-01 | -1      | 3.05     | 259     | 45               | yes               |
| 2002-10-01 | 2004-05-03 | 1       | 19.00    | 1,220   | -143             | yes               |
| 2004-05-03 | 2004-10-01 | -1      | 5.00     | -48     | -1               | no                |
| 2004-10-01 | 2005-01-03 | 1       | 3.05     | 78      | -8               | yes               |
| 2005-01-03 | 2005-12-01 | -1      | 11.00    | 15      | 14               | yes               |
| 2005-12-01 | 2006-03-01 | 1       | 2.86     | 93      | -10              | yes               |
| 2006-03-01 | 2007-05-01 | -1      | 13.95    | -59     | 7                | yes               |
| 2007-05-01 | 2007-08-01 | 1       | 3.05     | -220    | 35               | no                |
| 2007-08-01 | 2008-03-03 | -1      | 7.00     | 809     | 131              | yes               |
| 2008-03-03 | 2008-06-02 | 1       | 3.00     | 138     | -10              | yes               |
| 2008-06-02 | 2009-01-02 | -1      | 7.10     | 2,161   | 346              | yes               |
| 2009-01-02 | 2010-04-01 | 1       | 14.90    | 3,470   | -437             | yes               |
| 2010-04-01 | 2010-08-02 | -1      | 4.00     | 141     | 29               | yes               |
| 2010-08-02 | 2011-04-01 | 1       | 8.05     | 380     | -38              | yes               |
| 2011-04-01 | 2012-01-03 | -1      | 9.05     | 568     | 103              | yes               |
| 2012-01-03 | 2012-06-01 | 1       | 4.95     | 229     | -20              | yes               |
| 2012-06-01 | 2012-09-04 | -1      | 3.10     | -388    | -48              | no                |
| 2012-09-04 | 2012-12-03 | 1       | 2.90     | 215     | -25              | yes               |
| 2012-12-03 | 2013-03-01 | -1      | 2.86     | -114    | -11              | no                |
| 2013-03-01 | 2013-06-03 | 1       | 3.05     | 37      | 0                | no                |
| 2013-06-03 | 2013-10-01 | -1      | 4.00     | -9      | 6                | yes               |
| 2013-10-01 | 2014-02-03 | 1       | 4.05     | 215     | -24              | yes               |
| 2014-02-03 | 2015-03-02 | -1      | 12.86    | -140    | -1               | no                |
| 2015-03-02 | 2015-06-01 | 1       | 3.00     | -23     | 8                | no                |
| 2015-06-01 | 2016-04-01 | -1      | 10.05    | 66      | 30               | yes               |
| 2016-04-01 | 2016-07-01 | 1       | 3.05     | 89      | -7               | yes               |
| 2016-07-01 | 2016-10-03 | -1      | 3.05     | -176    | -20              | no                |
| 2016-10-03 | 2017-03-01 | 1       | 4.86     | 215     | -23              | yes               |
| 2017-03-01 | 2019-03-01 | -1      | 23.95    | -173    | 9                | yes               |
| 2019-03-01 | 2019-06-03 | 1       | 3.05     | -25     | 8                | no                |
| 2019-06-03 | 2019-11-01 | -1      | 5.10     | -191    | -20              | no                |
| 2019-11-01 |            | 1       | 1.86     | 115     | -14              | yes               |

### Zero-delay money a year beside the review's figures

The review measured on ICE's own observation dates, which include 216 non-trading days. No pass mark for the comparators.

| rule      | schedule       |   repo |   review | difference   |
|:----------|:---------------|-------:|---------:|:-------------|
| composite | phase mean     |    356 |      366 | -3%          |
| always +1 | phase mean     |    144 |      143 | +0%          |
| valuation | phase mean     |     89 |       87 | +3%          |
| trend     | phase mean     |    267 |      274 | -2%          |
| gate      | phase mean     |    163 |      163 | +0%          |
| composite | first of month |    440 |      441 | -0%          |
| always +1 | first of month |    144 |      144 | -0%          |
| valuation | first of month |    125 |      125 | -0%          |
| trend     | first of month |    298 |      311 | -4%          |
| gate      | first of month |    192 |      213 | -10%         |

## Second look, 2020 to latest (scored once)

- Scored once, with the code at commit `5edf1a5`, on 2020-01-01 to 2026-11-06 (target used to 2026-11-06).
- Rule fixed in the design before this run: the build stops if the composite's money a year, averaged over the 21 decision-day phases at the timing of record, is below zero. The comparison with always +1 has no pass mark.
- Every path continues from 1997: standing scores, hold clocks and the 21 grids carry over. Only money from 2020-01-01 on is counted.
- This sample is small and not clean: v2 was scored on it once at 63 days on the proxy target, the choice of v2's themes saw its statistics, and it holds about 13 independent six-month windows. It can refute the model. It cannot confirm it.
- Verdict: PASS. The composite's money a year averaged over the 21 phases is 334bp.

### First-of-month schedule

Money is bp of return a year per unit of tilt. Columns without a delay use the timing of record. Displaced signal: the same score path shifted in time by 12 months or more; the last column is the share of shifts that made at least as much.

|           | money a year   | return to risk   | worst drawdown   | money a year, delay 0   | money a year, delay 5   | changes a year   | calls   | calls that made money   | mean call   | worst call   | best call   | displaced signal, mean   | displaced signal, sd   | displaced at or above   |
|:----------|:---------------|:-----------------|:-----------------|:------------------------|:------------------------|:-----------------|:--------|:------------------------|:------------|:-------------|:------------|:-------------------------|:-----------------------|:------------------------|
| composite | 394            | 0.68             | -1,317           | 393                     | 378                     | 1.90             | 14      | 71%                     | 193         | -125         | 1,074       | -5                       | 184                    | 3%                      |
| always +1 | 120            | 0.21             | -2,089           | 120                     | 120                     | 0.00             | 1       | 100%                    | 824         | 824          | 824         | 120                      | 0                      | 100%                    |
| valuation | 88             | 0.15             | -1,878           | 75                      | 243                     | 0.88             | 7       | 86%                     | 86          | -492         | 298         | -13                      | 137                    | 15%                     |
| trend     | 72             | 0.13             | -1,790           | 84                      | -54                     | 2.48             | 18      | 44%                     | 27          | -217         | 563         | 14                       | 198                    | 36%                     |
| gate      | 110            | 0.70             | -429             | 114                     | 122                     | 2.63             | 10      | 50%                     | 75          | -83          | 379         | -1                       | 110                    | 17%                     |

### Money a year by sub-period (timing of record)

|           | 2020 on   |
|:----------|:----------|
| composite | 394       |
| always +1 | 120       |
| valuation | 88        |
| trend     | 72        |
| gate      | 110       |

### Across the 21 decision-day phases: mean (minimum to maximum)

|           | money a year      | return to risk        | worst drawdown            | money a year, delay 0   | return to risk, delay 0   | worst drawdown, delay 0   | changes a year      | worst call            |
|:----------|:------------------|:----------------------|:--------------------------|:------------------------|:--------------------------|:--------------------------|:--------------------|:----------------------|
| composite | 334 (157 to 493)  | 0.58 (0.26 to 0.87)   | -1,360 (-1,780 to -1,196) | 345 (139 to 497)        | 0.60 (0.23 to 0.87)       | -1,347 (-1,794 to -1,189) | 2.14 (1.75 to 2.48) | -193 (-267 to -27)    |
| always +1 | 120 (120 to 120)  | 0.21 (0.21 to 0.21)   | -2,089 (-2,089 to -2,089) | 120 (120 to 120)        | 0.21 (0.21 to 0.21)       | -2,089 (-2,089 to -2,089) | 0.00 (0.00 to 0.00) | 824 (824 to 824)      |
| valuation | 329 (34 to 550)   | 0.52 (0.06 to 0.80)   | -1,055 (-1,878 to -658)   | 320 (6 to 545)          | 0.51 (0.01 to 0.80)       | -1,068 (-1,945 to -658)   | 0.69 (0.58 to 1.02) | -496 (-529 to -468)   |
| trend     | -180 (-471 to 44) | -0.28 (-0.55 to 0.08) | -2,294 (-3,887 to -1,765) | -158 (-499 to 81)       | -0.25 (-0.53 to 0.14)     | -2,230 (-3,887 to -1,765) | 2.46 (2.19 to 2.63) | -970 (-2,069 to -224) |
| gate      | 62 (-16 to 110)   | 0.36 (-0.10 to 0.66)  | -436 (-595 to -329)       | 58 (-17 to 112)         | 0.34 (-0.10 to 0.70)      | -438 (-596 to -336)       | 2.55 (2.19 to 2.92) | -162 (-267 to -68)    |

### The composite's calls (first-of-month schedule, timing of record)

Money in bp of return per unit of tilt over the life of the call.

| start      | end        | score   | months   | money   | OAS change, bp   | direction right   |
|:-----------|:-----------|:--------|:---------|:--------|:-----------------|:------------------|
| 2019-11-01 | 2020-02-03 | 1       | 2.95     | -25     | -9               | yes               |
| 2020-02-03 | 2020-05-01 | -1      | 2.95     | 746     | 114              | yes               |
| 2020-05-01 | 2021-07-01 | 1       | 14.00    | 1,074   | -133             | yes               |
| 2021-07-01 | 2022-01-03 | -1      | 6.10     | 16      | 9                | yes               |
| 2022-01-03 | 2022-04-01 | 1       | 2.95     | -125    | 22               | no                |
| 2022-04-01 | 2022-08-01 | -1      | 3.90     | 183     | 33               | yes               |
| 2022-08-01 | 2024-05-01 | 1       | 20.95    | 652     | -61              | yes               |
| 2024-05-01 | 2024-10-01 | -1      | 5.00     | -33     | 1                | yes               |
| 2024-10-01 | 2025-01-02 | 1       | 3.05     | 77      | -8               | yes               |
| 2025-01-02 | 2025-06-02 | -1      | 4.86     | 4       | 6                | yes               |
| 2025-06-02 | 2025-11-03 | 1       | 5.10     | 76      | -6               | yes               |
| 2025-11-03 | 2026-05-01 | -1      | 5.86     | -61     | -3               | no                |
| 2026-05-01 | 2026-08-03 | 1       | 3.00     | 33      | -2               | yes               |
| 2026-08-03 |            | -1      | 3.19     | 84      | 15               | yes               |
