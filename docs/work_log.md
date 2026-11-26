# Work log

The memory of this folder. An assistant starts every session by reading it and ends every phase by adding to it, newest entry at the bottom. Jeff reads it to see where things stand. Keep entries short: the date, what was done, the test result, what is open.

## 2026-11-26. Handover from the home machine

State of the folder as it left home:

- The model is frozen and unchanged: 20 factors, six themes, a monthly call with a three-date hold. Its evidence is in `research/09_six_month.md`.
- Seven changes have been tested against it and none adopted: five challengers on 2026-11-24, a neutral zone and the candidate block b6 on 2026-11-26. The list is in `docs/model/model_document.md`, section 11.
- Everything that needs no terminal is built and tested: the Bloomberg pull with its budget, the switch that reads the inputs and the target from the pulled files, notebook section 9, the block test, the README charts.
- The whole work path was run end to end on a clean copy, with the home data written as Bloomberg files: target import, daily reading, transfer check, notebook and chart script all worked, and the reading equalled the home reading.
- Never run anywhere: the two functions in `scripts/bbg_pull.py` that talk to the terminal.
- The pull stores values through yesterday only, so a reading is for the last completed trading day.
- Six of the 52 Bloomberg series in `config/bloomberg.yaml` are confirmed (Jeff, on the terminal, 2026-11-26): `LUACOAS Index`, month-end values from 1989-06-30 and daily from 2000-08-15, with 80, 80 and 90bp on the three anchor dates exactly; `H15T2Y Index` and `H15T30Y Index`, daily back into the 1970s; `H15T10Y Index` and `H15T20Y Index` from 1952; `H15X10YR Index` from 2003-03-31. The other 46 are candidates.
- Because the Bloomberg index is daily only from 2000-08-15, money on it is measured from 2000-12, not from 1997-05. The home model's figures for that same window, on the ICE index, are 497bp a year on the first trading day of the month and 378 averaged over the 21 decision days (`config/challenger.yaml`, `reproduce_from`). The transfer check compares with those.
- The home machine's records did not come along: its run history, its log of submitted scores and its data stay there. Jeff logs the submission that is in force after the first reading here (`copilot-implement.md`, Phase 7).

Next: `docs/work_machine_handoff.md`, Part 1.

Open questions for Jeff:

- Whether to put a FRED key in `.env` on this machine. Only four candidate series use it.
