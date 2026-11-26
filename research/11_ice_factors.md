# ICE-based factors (c3): evidence

Written by `research/p11_ice_factors.py dev` at commit `3f3766e`. Design and rejection rule: `docs/superpowers/specs/2026-11-24-ice-factors-design.md`, fixed before this run.

- Development sample, outcomes to 2019-12-31, same snapshot, target, yardstick, hold and timing of record as `research/09_six_month.md`.
- Harness check: the frozen composite gives 344bp a year over the phases and 436bp on the first-of-month schedule, as in the 09 report.
- c3: the frozen composite with factors A3, A4, A5, A6, A7, A8, C3, C4, C5 switched on at the signs and weights in `config/factors.yaml`. Nothing fitted.
- ICE inputs from `ice_history_v2.parquet`, sha256 `9789c8623357fba71e221ee9edb233ac280edbd7d083939ccdb1c985300a59b4` (outside git).
- First reading of each ICE factor: A3 2002-01, A4 2002-02, A5 2002-01, A6 2002-02, A7 2002-01, A8 2002-01, C3 2002-02, C4 2003-02, C5 2004-02. Before the first of these c3 equals the frozen composite.
- Not a blind test: the review screened these series on this sample. In sample for every factor and sign.

## Verdict

| condition                          | c3 against the frozen composite   | met   |
|:-----------------------------------|:----------------------------------|:------|
| 1. whole window, phase mean        | 339 against 344                   | no    |
| 2. outside 2007-2009, phase mean   | 146 against 135                   | yes   |
| 3. 2007-2009, at least 75%         | 1,603 against 1,718 (93%)         | yes   |
| 4. first-of-month schedule         | 280 against 436                   | no    |
| 5. phases above, at least 16 of 21 | 14                                | no    |

Verdict: `REJECTED`

## Development sample (1997-05 to 2019-12)

### Money a year, mean over the 21 decision-day phases (timing of record)

|                     | whole window   | outside 2007-2009   | 2007-2009   |
|:--------------------|:---------------|:--------------------|:------------|
| frozen composite    | 344            | 135                 | 1,718       |
| c3 with ICE factors | 339            | 146                 | 1,603       |

### First-of-month schedule

|                     | money a year   | return to risk   | worst drawdown   | money a year, delay 0   | money a year, delay 5   | changes a year   | calls   | calls that made money   | mean call   | worst call   | best call   | displaced signal, mean   | displaced signal, sd   | displaced at or above   |
|:--------------------|:---------------|:-----------------|:-----------------|:------------------------|:------------------------|:-----------------|:--------|:------------------------|:------------|:-------------|:------------|:-------------------------|:-----------------------|:------------------------|
| frozen composite    | 436            | 0.86             | -680             | 440                     | 414                     | 1.90             | 44      | 59%                     | 225         | -388         | 3,470       | -17                      | 128                    | 0%                      |
| always +1           | 144            | 0.27             | -3,566           | 144                     | 144                     | 0.00             | 1       | 100%                    | 3,257       | 3,257        | 3,257       | 144                      | 0                      | 100%                    |
| c3 with ICE factors | 280            | 0.54             | -1,402           | 295                     | 224                     | 2.07             | 48      | 54%                     | 132         | -417         | 2,662       | -9                       | 129                    | 2%                      |

### Money a year by sub-period, first-of-month schedule

|                     | 1997-2006   | 2007-2009   | 2010-2019   | outside 2007-2009   |
|:--------------------|:------------|:------------|:------------|:--------------------|
| frozen composite    | 259         | 2,032       | 129         | 193                 |
| always +1           | 101         | 52          | 213         | 158                 |
| c3 with ICE factors | 246         | 1,358       | -10         | 116                 |

### Across the 21 decision-day phases: mean (minimum to maximum)

|                     | money a year     | return to risk      | worst drawdown            | money a year, delay 0   | return to risk, delay 0   | worst drawdown, delay 0   | changes a year      | worst call             |
|:--------------------|:-----------------|:--------------------|:--------------------------|:------------------------|:--------------------------|:--------------------------|:--------------------|:-----------------------|
| frozen composite    | 344 (256 to 434) | 0.69 (0.49 to 0.89) | -1,070 (-1,402 to -718)   | 356 (271 to 448)        | 0.71 (0.52 to 0.91)       | -1,037 (-1,385 to -603)   | 1.96 (1.90 to 2.16) | -399 (-553 to -225)    |
| always +1           | 144 (144 to 144) | 0.27 (0.27 to 0.27) | -3,566 (-3,566 to -3,566) | 144 (144 to 144)        | 0.27 (0.27 to 0.27)       | -3,566 (-3,566 to -3,566) | 0.00 (0.00 to 0.00) | 3,257 (3,257 to 3,257) |
| c3 with ICE factors | 339 (244 to 389) | 0.68 (0.47 to 0.79) | -1,096 (-1,450 to -718)   | 353 (255 to 406)        | 0.71 (0.48 to 0.83)       | -1,060 (-1,433 to -603)   | 2.10 (1.90 to 2.25) | -426 (-553 to -219)    |

### Calls of c3 with ICE factors (first-of-month schedule, timing of record)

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
| 2002-07-01 | 2002-11-01 | -1      | 4.14     | 278     | 51               | yes               |
| 2002-11-01 | 2004-06-01 | 1       | 18.86    | 1,197   | -142             | yes               |
| 2004-06-01 | 2004-10-01 | -1      | 4.05     | -89     | -8               | no                |
| 2004-10-01 | 2005-01-03 | 1       | 3.05     | 78      | -8               | yes               |
| 2005-01-03 | 2006-02-01 | -1      | 12.95    | -57     | 6                | yes               |
| 2006-02-01 | 2006-06-01 | 1       | 3.95     | 1       | 4                | no                |
| 2006-06-01 | 2006-11-01 | -1      | 5.10     | -26     | 2                | yes               |
| 2006-11-01 | 2007-03-01 | 1       | 3.81     | 65      | -5               | yes               |
| 2007-03-01 | 2007-06-01 | -1      | 3.05     | 4       | 4                | yes               |
| 2007-06-01 | 2007-09-04 | 1       | 3.10     | -348    | 54               | no                |
| 2007-09-04 | 2008-05-01 | -1      | 7.90     | 594     | 105              | yes               |
| 2008-05-01 | 2008-08-01 | 1       | 3.05     | -260    | 47               | no                |
| 2008-08-01 | 2009-02-02 | -1      | 6.00     | 1,359   | 231              | yes               |
| 2009-02-02 | 2010-06-01 | 1       | 15.90    | 2,662   | -324             | yes               |
| 2010-06-01 | 2010-10-01 | -1      | 4.10     | -227    | -23              | no                |
| 2010-10-01 | 2011-04-01 | 1       | 6.00     | 320     | -34              | yes               |
| 2011-04-01 | 2011-11-01 | -1      | 7.05     | 437     | 78               | yes               |
| 2011-11-01 | 2012-06-01 | 1       | 6.95     | 97      | 5                | no                |
| 2012-06-01 | 2012-09-04 | -1      | 3.10     | -388    | -48              | no                |
| 2012-09-04 | 2012-12-03 | 1       | 2.90     | 215     | -25              | yes               |
| 2012-12-03 | 2013-03-01 | -1      | 2.86     | -114    | -11              | no                |
| 2013-03-01 | 2013-06-03 | 1       | 3.05     | 37      | 0                | no                |
| 2013-06-03 | 2013-10-01 | -1      | 4.00     | -9      | 6                | yes               |
| 2013-10-01 | 2014-02-03 | 1       | 4.05     | 215     | -24              | yes               |
| 2014-02-03 | 2015-03-02 | -1      | 12.86    | -140    | -1               | no                |
| 2015-03-02 | 2015-06-01 | 1       | 3.00     | -23     | 8                | no                |
| 2015-06-01 | 2015-11-02 | -1      | 5.14     | 115     | 26               | yes               |
| 2015-11-02 | 2016-02-01 | 1       | 2.90     | -251    | 42               | no                |
| 2016-02-01 | 2016-05-02 | -1      | 3.00     | -417    | -53              | no                |
| 2016-05-02 | 2016-09-01 | 1       | 4.10     | 149     | -14              | yes               |
| 2016-09-01 | 2016-12-01 | -1      | 3.00     | -63     | -4               | no                |
| 2016-12-01 | 2017-03-01 | 1       | 2.86     | 151     | -17              | yes               |
| 2017-03-01 | 2019-02-01 | -1      | 23.05    | -114    | 16               | yes               |
| 2019-02-01 | 2019-06-03 | 1       | 3.95     | 34      | 1                | no                |
| 2019-06-03 | 2019-11-01 | -1      | 5.10     | -191    | -20              | no                |
| 2019-11-01 |            | 1       | 1.86     | 115     | -14              | yes               |

### Direction at 63 trading days, first-of-month raw calls with no hold (for information)

Rank IC is the composite against the change that followed: positive means a high reading was followed by wider spreads.

|                     | months   | direction right   | share followed by wider   | rank IC   |
|:--------------------|:---------|:------------------|:--------------------------|:----------|
| frozen composite    | 265      | 57.7%             | 41.9%                     | +0.16     |
| c3 with ICE factors | 265      | 55.1%             | 41.9%                     | +0.17     |
