# Neutral zone: design

Written 2026-11-26, before any outcome was measured. Asked for by Jeff the same day: a zone around zero where the score is 0, with a trigger to enter a call and a nearer trigger to return to neutral, as in the rates model.

## What changes and what does not

The frozen rule calls -1 whenever the composite is above zero and +1 otherwise, so a composite of +0.02 and one of +1.20 give the same call. The challenger keeps the composite, the monthly decision date, the three-date hold and the one-day delay, and replaces the sign with three states:

- **-1** once the composite is above **+enter**, kept until the composite is back at or below **+leave**
- **+1** once the composite is below **-enter**, kept until the composite is back at or above **-leave**
- **0** otherwise

Any change of state, to or from 0, must stand for three decision dates, like every score. Nothing else is touched: the composite, its factors and their pin are the same.

This is a study and a notebook display. It does not change the score of record, the daily reading, the forward record or the tripwires. Whether the banded score ever becomes the score of record is Jeff's decision under change control (`model_document.md`, section 8).

## Why the thresholds are not 0.5, 0.75, 1 and 1.5 on the composite

Those numbers are z-score units. The composite is the average of six theme z-scores, and an average of six is much less spread out than any one of them: on the development sample its standard deviation is 0.55, not 1. Measured on the inputs alone, with no outcome involved:

| Threshold on the composite | Decision dates beyond it, 1997 to 2019 |
|---|---|
| 0.25 | 60% |
| 0.50 | 30% |
| 0.75 | 18% |
| 1.00 | 10% |
| 1.50 | 0.4% |

A band at 1.0 would leave the model neutral nine months in ten, and one at 1.5 would never leave neutral. So the grid is set in standard deviations of the composite, which is what a z-score threshold means, and rounded to the nearest 0.05:

| Jeff's z threshold | Entry on the composite | Return to neutral (half) |
|---|---|---|
| 0.5 sd | 0.25 | 0.125 |
| 0.75 sd | 0.40 | 0.20 |
| 1.0 sd | 0.55 | 0.275 |
| 1.5 sd | 0.80 | 0.40 |

The return trigger is half the entry trigger, the ratio of the rates model (0.5 and 0.25). It is not searched.

## How a threshold is judged

A rule that sits out part of the time cannot be compared on money alone: it will usually make less, because it holds a position less often. The fair question is whether the money it gives up was worth the risk taken to earn it. So the measure is **return to risk**: money a year over the variability of monthly money, which the evidence tables already report for the frozen rule.

Sample: the development sample only, 1997-05 to 2019-12, at the timing of record, on each of the 21 possible decision days, on the frozen snapshot. Nothing from 2020 onward is computed for any band.

A threshold **qualifies** only if all three hold:

1. Its return to risk is above the frozen rule's in at least 16 of the 21 decision-day phases. One lucky decision day is not enough.
2. It keeps at least 75% of the frozen rule's money in 2007 to 2009 (mean over the phases). Most of the model's value was made there; a band that misses it is not acceptable. This is the floor every challenger has faced.
3. It made at least 20 calls (mean over the phases). A result that rests on a handful of calls is not evidence.

**The choice:** among the thresholds that qualify, the one with the highest return to risk (mean over the phases). **If none qualifies, no neutral zone is adopted**, the notebook shows the study and nothing else, and Jeff decides what to do next.

## What a result means

- Four thresholds are tried and the best is kept, so the chosen one's figures are flattered. All four are reported.
- The sample is the one the model was built on. This is the sixth look at it.
- A chosen band is shown in the notebook with no vote and its money is counted forward from 2026-11-26 only. That forward record is the only clean evidence it will ever have.
- A band can raise return to risk and still make less money. The report states both, so the cost of neutrality is in plain sight.
