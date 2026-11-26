# Decision schedule (c5): evidence

Written by `research/p13_schedule.py dev` at commit `f90c175`. Design and rejection rule: `docs/superpowers/specs/2026-11-24-decision-schedule-design.md`, fixed before this run.

- Development sample 1997-05-01 to 2019-12-31, same snapshot, target, yardstick and timing of record as `research/09_six_month.md`. Harness check: the frozen rule gives 344bp a year over the phases and 436bp on the first-of-month schedule, as in the 09 report.
- c5: the frozen composite decided on every trading day; a score must stand 63 trading days. Nothing else changes.
- The benchmark is the monthly rule's mean over its 21 decision-day phases. The first-of-month schedule is one favorable draw from that range.
- Fifth challenger scored on this sample on 2026-11-24. Index spreads are evaluated prices: part of any gain from acting sooner may not be tradable.

## Verdict

| condition                                       | c5 against the monthly rule   | met   |
|:------------------------------------------------|:------------------------------|:------|
| 1. whole window, above the phase mean           | 454 against 344               | yes   |
| 2. position difference test, p at or below 0.05 | p = 0.164                     | no    |
| 3. outside 2007-2009, above the phase mean      | 232 against 135               | yes   |
| 4. 2007-2009, at least 75% of the phase mean    | 1,914 against 1,718 (111%)    | yes   |

Verdict: `REJECTED`

Changes a year: 2.34 (at or below 3.0; the monthly rule makes 1.96).

## Development sample

### The schedules side by side (timing of record)

|                                | money a year   | return to risk   | worst drawdown   | changes a year   | calls   | calls that made money   |
|:-------------------------------|:---------------|:-----------------|:-----------------|:-----------------|:--------|:------------------------|
| monthly, mean of the 21 phases | 344            | 0.69             | -1,070           | 1.96             | 45      | 55%                     |
| monthly, first of month        | 436            | 0.86             | -680             | 1.90             | 44      | 59%                     |
| c5, every trading day          | 454            | 0.90             | -1,037           | 2.34             | 54      | 70%                     |

### Position difference test

Position of c5 less the position of each monthly phase, against the same daily path displaced by 252 trading days or more.

| money a year against the phase mean   | displaced paths, mean (sd)   | p     | shifts   | days on which the positions differ   |
|:--------------------------------------|:-----------------------------|:------|:---------|:-------------------------------------|
| +110                                  | +13 (98)                     | 0.164 | 5202     | 24%                                  |

### Money a year by sub-period

|                         | 1997-2006   | 2007-2009   | 2010-2019   | outside 2007-2009   |
|:------------------------|:------------|:------------|:------------|:--------------------|
| monthly, first of month | 259         | 2,032       | 129         | 193                 |
| c5, every trading day   | 358         | 1,914       | 111         | 232                 |

### c5 at other delays between the decision and the position (trading days)

|                       | delay 0   | delay 1   | delay 5   |
|:----------------------|:----------|:----------|:----------|
| c5, every trading day | 466       | 454       | 440       |

### Calls of c5 (timing of record)

| start      | end        | score   | months   | money   | OAS change, bp   | direction right   |
|:-----------|:-----------|:--------|:---------|:--------|:-----------------|:------------------|
| 1997-04-02 | 1997-08-04 | 1       | 4.10     | 36      | -2               | yes               |
| 1997-08-04 | 1997-11-04 | -1      | 3.10     | 77      | 13               | yes               |
| 1997-11-04 | 1998-06-11 | 1       | 7.14     | 16      | 4                | no                |
| 1998-06-11 | 1998-11-02 | -1      | 4.76     | 477     | 74               | yes               |
| 1998-11-02 | 1999-08-09 | 1       | 9.14     | 249     | -23              | yes               |
| 1999-08-09 | 1999-11-05 | -1      | 3.00     | -58     | -4               | no                |
| 1999-11-05 | 2000-02-07 | 1       | 3.00     | 37      | -1               | yes               |
| 2000-02-07 | 2000-06-01 | -1      | 3.81     | 367     | 59               | yes               |
| 2000-06-01 | 2000-10-10 | 1       | 4.33     | 103     | -6               | yes               |
| 2000-10-10 | 2001-01-10 | -1      | 3.00     | 105     | 22               | yes               |
| 2001-01-10 | 2001-08-27 | 1       | 7.52     | 399     | -42              | yes               |
| 2001-08-27 | 2001-11-30 | -1      | 3.00     | 107     | 22               | yes               |
| 2001-11-30 | 2002-07-01 | 1       | 6.90     | -11     | 16               | no                |
| 2002-07-01 | 2002-10-01 | -1      | 3.05     | 259     | 45               | yes               |
| 2002-10-01 | 2004-03-10 | 1       | 17.24    | 1,171   | -138             | yes               |
| 2004-03-10 | 2004-10-01 | -1      | 6.76     | -96     | -6               | no                |
| 2004-10-01 | 2004-12-31 | 1       | 3.00     | 78      | -8               | yes               |
| 2004-12-31 | 2005-12-01 | -1      | 11.05    | 15      | 14               | yes               |
| 2005-12-01 | 2006-03-06 | 1       | 3.00     | 87      | -9               | yes               |
| 2006-03-06 | 2006-08-15 | -1      | 5.38     | 22      | 9                | yes               |
| 2006-08-15 | 2006-11-13 | 1       | 3.00     | 52      | -4               | yes               |
| 2006-11-13 | 2007-02-15 | -1      | 3.00     | -72     | -7               | no                |
| 2007-02-15 | 2007-05-17 | 1       | 3.00     | -19     | 6                | no                |
| 2007-05-17 | 2007-08-27 | -1      | 3.33     | 347     | 54               | yes               |
| 2007-08-27 | 2007-11-26 | 1       | 3.00     | -290    | 47               | no                |
| 2007-11-26 | 2008-02-27 | -1      | 3.00     | 322     | 54               | yes               |
| 2008-02-27 | 2008-06-02 | 1       | 3.14     | 51      | 3                | no                |
| 2008-06-02 | 2009-01-02 | -1      | 7.10     | 2,161   | 346              | yes               |
| 2009-01-02 | 2010-02-08 | 1       | 13.14    | 3,227   | -406             | yes               |
| 2010-02-08 | 2010-07-30 | -1      | 5.71     | -102    | -2               | no                |
| 2010-07-30 | 2011-03-10 | 1       | 7.33     | 364     | -37              | yes               |
| 2011-03-10 | 2011-11-02 | -1      | 7.86     | 412     | 76               | yes               |
| 2011-11-02 | 2012-04-09 | 1       | 5.10     | 275     | -25              | yes               |
| 2012-04-09 | 2012-07-13 | -1      | 3.19     | -36     | 3                | yes               |
| 2012-07-13 | 2012-11-09 | 1       | 3.90     | 393     | -48              | yes               |
| 2012-11-09 | 2013-02-14 | -1      | 3.10     | -110    | -10              | no                |
| 2013-02-14 | 2013-05-16 | 1       | 3.00     | 72      | -5               | yes               |
| 2013-05-16 | 2013-09-17 | -1      | 4.05     | 45      | 14               | yes               |
| 2013-09-17 | 2013-12-16 | 1       | 3.00     | 190     | -22              | yes               |
| 2013-12-16 | 2014-05-05 | -1      | 4.52     | -194    | -21              | no                |
| 2014-05-05 | 2014-08-04 | 1       | 3.00     | 34      | -1               | yes               |
| 2014-08-04 | 2015-02-18 | -1      | 6.48     | 118     | 27               | yes               |
| 2015-02-18 | 2015-05-19 | 1       | 3.00     | 75      | -6               | yes               |
| 2015-05-19 | 2015-11-20 | -1      | 6.19     | 122     | 29               | yes               |
| 2015-11-20 | 2016-02-24 | 1       | 3.00     | -316    | 52               | no                |
| 2016-02-24 | 2016-05-24 | -1      | 3.00     | -455    | -59              | no                |
| 2016-05-24 | 2016-08-23 | 1       | 3.00     | 143     | -15              | yes               |
| 2016-08-23 | 2016-11-21 | -1      | 3.00     | -55     | -3               | no                |
| 2016-11-21 | 2017-02-23 | 1       | 3.00     | 131     | -14              | yes               |
| 2017-02-23 | 2019-02-20 | -1      | 23.81    | -171    | 9                | yes               |
| 2019-02-20 | 2019-05-21 | 1       | 3.00     | 79      | -7               | yes               |
| 2019-05-21 | 2019-09-09 | -1      | 3.62     | -38     | 0                | no                |
| 2019-09-09 | 2019-12-10 | 1       | 3.10     | 155     | -18              | yes               |
| 2019-12-10 |            | -1      | 0.62     | -48     | -6               | no                |
