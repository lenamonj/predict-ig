# News theme (c4): evidence

Design and rules: `docs/superpowers/specs/2026-11-24-news-theme-design.md`, fixed before any run. Every section below is written once.

## Pre-1997 check: policy uncertainty against the Moody's Baa spread

Written by `research/p12_news.py replicate` at commit `4f1243b`, before the development run.

- Monthly. Factor: the historical policy uncertainty index (Baker, Bloom and Davis, six newspapers, 1900 to 2014) against its own trailing 120 months (at least 60), capped at 3.0; and its one-month log change, standardized the same way.
- Outcome: Moody's Baa yield less the long-term government yield (FRED `BAA`, `LTGOVTBD`), month t+4 less month t+1.
- p: the share of circular shifts of the factor (12 months or more) with an IC at least as far in the predicted direction.
- This sample has never been scored in this repo. It cannot pass or fail the challenger.

| signal months      | factor                                     | months   | rank IC   | one-sided p   | sign as predicted   |
|:-------------------|:-------------------------------------------|:---------|:----------|:--------------|:--------------------|
| 1926-01 to 1996-08 | level (predicted IC below zero)            | 848      | -0.043    | 0.226         | yes                 |
| 1926-01 to 1996-08 | one-month change (predicted IC above zero) | 848      | +0.007    | 0.413         | yes                 |
| 1946-01 to 1996-08 | level (predicted IC below zero)            | 608      | -0.082    | 0.058         | yes                 |
| 1946-01 to 1996-08 | one-month change (predicted IC above zero) | 608      | -0.004    | 0.543         | no                  |

## Development sample (1997-05 to 2019-12)

Written by `research/p12_news.py dev` at commit `d23535c`.

- Outcomes to 2019-12-31, same snapshot, target, yardstick, hold and timing of record as `research/09_six_month.md`. Harness check: the frozen composite gives 344bp a year over the phases and 436bp on the first-of-month schedule, as in the 09 report.
- c4: the frozen composite plus a seventh theme, News: N1 News sentiment, level (sign +1, weight 1); N2 News sentiment, 21-day change (sign -1, weight 2); N3 Policy uncertainty, level (sign -1, weight 1); N4 Policy uncertainty, 21-day change (sign +1, weight 2). Nothing fitted.
- Vintages: SF Fed sentiment as captured 2022-04-25, usable 8 calendar days after each date; daily EPU as captured 2019-12-29, usable 1 day after. File hashes: `054ed794e116b9b8`, `687a74c17a17fcb6`.
- First reading of each news factor: N1 1990-12, N2 1991-01, N3 1991-01, N4 1991-02.
- In sample for every existing factor and sign. Fourth challenger scored on this sample on 2026-11-24.

### Verdict

| condition                              | c4 against the frozen composite   | met   |
|:---------------------------------------|:----------------------------------|:------|
| 1. whole window, phase mean above      | 307 against 344                   | no    |
| 2. difference test, p at or below 0.05 | p = 0.848                         | no    |
| 3. outside 2007-2009, phase mean above | 136 against 135                   | yes   |
| 4. 2007-2009, at least 75%             | 1,428 against 1,718 (83%)         | yes   |

Verdict: `REJECTED`

### The difference test

Money of the score difference (challenger less frozen composite), mean over the 21 phases, against the same path displaced in time by 12 decision dates or more.

| challenger                      | money a year against the frozen composite   | displaced paths, mean (sd)   | p     | shifts   | decision dates where the score differs   |
|:--------------------------------|:--------------------------------------------|:-----------------------------|:------|:---------|:-----------------------------------------|
| c4 with the news theme          | -38                                         | +1 (41)                      | 0.848 | 249      | 12%                                      |
| c1 (earlier study, calibration) | +9                                          | +12 (36)                     | 0.548 | 249      | 8%                                       |
| c2 (earlier study, calibration) | -35                                         | +15 (65)                     | 0.848 | 249      | 12%                                      |

c4 is above the frozen composite in 9 of 21 phases (for information).

### Money a year, mean over the 21 decision-day phases (timing of record)

|                        | whole window   | outside 2007-2009   | 2007-2009   |
|:-----------------------|:---------------|:--------------------|:------------|
| frozen composite       | 344            | 135                 | 1,718       |
| c4 with the news theme | 307            | 136                 | 1,428       |

### First-of-month schedule (for information)

|                        | money a year   | return to risk   | worst drawdown   | money a year, delay 0   | money a year, delay 5   | changes a year   | calls   | calls that made money   | mean call   | worst call   | best call   | displaced signal, mean   | displaced signal, sd   | displaced at or above   |
|:-----------------------|:---------------|:-----------------|:-----------------|:------------------------|:------------------------|:-----------------|:--------|:------------------------|:------------|:-------------|:------------|:-------------------------|:-----------------------|:------------------------|
| frozen composite       | 436            | 0.86             | -680             | 440                     | 414                     | 1.90             | 44      | 59%                     | 225         | -388         | 3,470       | -17                      | 128                    | 0%                      |
| always +1              | 144            | 0.27             | -3,566           | 144                     | 144                     | 0.00             | 1       | 100%                    | 3,257       | 3,257        | 3,257       | 144                      | 0                      | 100%                    |
| c4 with the news theme | 173            | 0.35             | -2,065           | 194                     | 102                     | 1.99             | 46      | 50%                     | 85          | -1,513       | 3,162       | -9                       | 130                    | 8%                      |

### Money a year by sub-period, first-of-month schedule

|                        | 1997-2006   | 2007-2009   | 2010-2019   | outside 2007-2009   |
|:-----------------------|:------------|:------------|:------------|:--------------------|
| frozen composite       | 259         | 2,032       | 129         | 193                 |
| always +1              | 101         | 52          | 213         | 158                 |
| c4 with the news theme | 160         | 620         | 52          | 105                 |

### Across the 21 decision-day phases: mean (minimum to maximum)

|                        | money a year     | return to risk      | worst drawdown          | money a year, delay 0   | return to risk, delay 0   | worst drawdown, delay 0   | changes a year      | worst call            |
|:-----------------------|:-----------------|:--------------------|:------------------------|:------------------------|:--------------------------|:--------------------------|:--------------------|:----------------------|
| frozen composite       | 344 (256 to 434) | 0.69 (0.49 to 0.89) | -1,070 (-1,402 to -718) | 356 (271 to 448)        | 0.71 (0.52 to 0.91)       | -1,037 (-1,385 to -603)   | 1.96 (1.90 to 2.16) | -399 (-553 to -225)   |
| c4 with the news theme | 307 (144 to 441) | 0.62 (0.27 to 0.90) | -1,322 (-2,519 to -684) | 320 (153 to 460)        | 0.64 (0.29 to 0.94)       | -1,270 (-2,388 to -718)   | 2.07 (1.99 to 2.25) | -650 (-1,549 to -227) |

### Calls of c4 with the news theme (first-of-month schedule, timing of record)

| start      | end        | score   | months   | money   | OAS change, bp   | direction right   |
|:-----------|:-----------|:--------|:---------|:--------|:-----------------|:------------------|
| 1997-05-01 | 1997-08-01 | -1      | 3.05     | -36     | -3               | no                |
| 1997-08-01 | 1997-11-03 | 1       | 3.10     | -70     | 12               | no                |
| 1997-11-03 | 1998-03-02 | -1      | 3.81     | 18      | 6                | yes               |
| 1998-03-02 | 1998-08-03 | 1       | 5.10     | -18     | 7                | no                |
| 1998-08-03 | 1998-11-02 | -1      | 3.05     | 432     | 66               | yes               |
| 1998-11-02 | 1999-10-01 | 1       | 10.95    | 303     | -28              | yes               |
| 1999-10-01 | 2000-01-03 | -1      | 3.05     | -51     | -3               | no                |
| 2000-01-03 | 2000-04-03 | 1       | 3.00     | -200    | 33               | no                |
| 2000-04-03 | 2000-07-03 | -1      | 3.00     | 112     | 22               | yes               |
| 2000-07-03 | 2000-11-01 | 1       | 4.05     | -63     | 17               | no                |
| 2000-11-01 | 2001-02-01 | -1      | 2.95     | -147    | -14              | no                |
| 2001-02-01 | 2001-09-04 | 1       | 7.05     | 230     | -19              | yes               |
| 2001-09-04 | 2001-12-03 | -1      | 2.81     | 88      | 19               | yes               |
| 2001-12-03 | 2004-06-01 | 1       | 29.86    | 908     | -75              | yes               |
| 2004-06-01 | 2004-10-01 | -1      | 4.05     | -89     | -8               | no                |
| 2004-10-01 | 2005-01-03 | 1       | 3.05     | 78      | -8               | yes               |
| 2005-01-03 | 2005-12-01 | -1      | 11.00    | 15      | 14               | yes               |
| 2005-12-01 | 2006-03-01 | 1       | 2.86     | 93      | -10              | yes               |
| 2006-03-01 | 2007-05-01 | -1      | 13.95    | -59     | 7                | yes               |
| 2007-05-01 | 2007-08-01 | 1       | 3.05     | -220    | 35               | no                |
| 2007-08-01 | 2007-11-01 | -1      | 3.10     | 159     | 28               | yes               |
| 2007-11-01 | 2008-02-01 | 1       | 2.95     | -466    | 74               | no                |
| 2008-02-01 | 2008-05-01 | -1      | 2.95     | 89      | 22               | yes               |
| 2008-05-01 | 2008-10-01 | 1       | 5.05     | -1,513  | 234              | no                |
| 2008-10-01 | 2009-01-02 | -1      | 3.05     | 605     | 109              | yes               |
| 2009-01-02 | 2010-06-01 | 1       | 16.86    | 3,162   | -389             | yes               |
| 2010-06-01 | 2010-10-01 | -1      | 4.10     | -227    | -23              | no                |
| 2010-10-01 | 2011-04-01 | 1       | 6.00     | 320     | -34              | yes               |
| 2011-04-01 | 2011-11-01 | -1      | 7.05     | 437     | 78               | yes               |
| 2011-11-01 | 2012-05-01 | 1       | 5.90     | 302     | -27              | yes               |
| 2012-05-01 | 2012-09-04 | -1      | 4.14     | -183    | -16              | no                |
| 2012-09-04 | 2012-12-03 | 1       | 2.90     | 215     | -25              | yes               |
| 2012-12-03 | 2013-03-01 | -1      | 2.86     | -114    | -11              | no                |
| 2013-03-01 | 2013-06-03 | 1       | 3.05     | 37      | 0                | no                |
| 2013-06-03 | 2013-12-02 | -1      | 6.05     | -139    | -9               | no                |
| 2013-12-02 | 2014-03-03 | 1       | 2.90     | 158     | -18              | yes               |
| 2014-03-03 | 2015-05-01 | -1      | 14.00    | -69     | 11               | yes               |
| 2015-05-01 | 2015-08-03 | 1       | 3.05     | -139    | 25               | no                |
| 2015-08-03 | 2016-04-01 | -1      | 7.95     | -49     | 10               | yes               |
| 2016-04-01 | 2016-07-01 | 1       | 3.05     | 89      | -7               | yes               |
| 2016-07-01 | 2016-10-03 | -1      | 3.05     | -176    | -20              | no                |
| 2016-10-03 | 2017-03-01 | 1       | 4.86     | 215     | -23              | yes               |
| 2017-03-01 | 2019-03-01 | -1      | 23.95    | -173    | 9                | yes               |
| 2019-03-01 | 2019-06-03 | 1       | 3.05     | -25     | 8                | no                |
| 2019-06-03 | 2019-10-01 | -1      | 4.00     | -111    | -10              | no                |
| 2019-10-01 |            | 1       | 2.95     | 196     | -24              | yes               |

### Direction at 63 trading days, first-of-month raw calls with no hold (for information)

|                        | months   | direction right   | share followed by wider   | rank IC   |
|:-----------------------|:---------|:------------------|:--------------------------|:----------|
| frozen composite       | 265      | 57.7%             | 41.9%                     | +0.16     |
| c4 with the news theme | 265      | 55.1%             | 41.9%                     | +0.16     |

### How much of the news theme is already in the others (first-of-month dates, inputs only)

|                                 | A     | B     | C     | D     | E     | I     |
|:--------------------------------|:------|:------|:------|:------|:------|:------|
| correlation with the news theme | +0.09 | +0.27 | +0.26 | -0.03 | +0.31 | +0.20 |
