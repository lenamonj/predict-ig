# Bloomberg implementation: instructions for GitHub Copilot

For the coding assistant on Jeff's work PC and for Jeff. Written at home on 2026-11-26, where there is no Bloomberg terminal. It is Part 3 of `docs/work_machine_handoff.md`. Everything that can be built without a terminal is built and tested; what is left is the work that needs one. Read `.github/copilot-instructions.md` first: its rules are never broken, and where this file and a rule disagree, the rule wins and you ask Jeff.

Start only after Parts 1 and 2 of the handoff are done: the environment is built, the tests pass, and `input_source` is `bloomberg`. From that point nothing on this machine is pulled from Yahoo Finance, and the model's inputs do not come from FRED: Bloomberg replaces both.

## For Jeff: how to start

Paste this into Copilot chat in agent mode:

```text
Read .github/copilot-instructions.md and copilot-implement.md in full before doing anything. Then carry out Phase 0 of copilot-implement.md, one step at a time: run each command in the terminal, compare what it prints with what the document says to expect, and stop at the first difference and show it to me. Do not start the next phase until I say so.
```

One phase per session works best. Phase 1 needs you at the terminal for about an hour.

## What is built and what is left

Built and tested at home, on made-up data or on the home data:

| Piece | Files | How it was checked |
|---|---|---|
| The pull, with its budget | `scripts/bbg_pull.py`, `ig_oas/data/bbg_plan.py`, `ig_oas/data/bbg_store.py` | A made-up terminal: the budget stops a request before it is sent, a rerun does not ask twice, a bad value writes nothing, an unconfirmed series is never requested |
| The series, the factors, the rule | `config/bloomberg.yaml` | The whole plan fits the limits; every block runs on the model's own machinery |
| The 17 inputs and the target from Bloomberg files | `input_source` in `config/settings.yaml`, `bbg:` keys in `config/series_map.yaml`, `ig_oas/data/load.py`, `ig_oas/pipeline.py` | Fed the home data in Bloomberg file format, it gives the home score on 372 of 372 monthly decision dates |
| Candidate factors | `ig_oas/candidates.py` | The FRED candidates run on live data at home |
| Notebook section 9 | `ig_oas/report.py`, `notebook/IG_score_details.ipynb` | Runs top to bottom at home; block b6 and half of b5 show from FRED data, the rest say what is missing |
| The test of a block | `research/p14_bloomberg.py`, `ig_oas/backtest/block_test.py` | The logic on made-up series; the script's `check` mode on b6 at home. No block has been tested |

| Finding a wrong input | `config/reference_readings.csv`, `ig_oas/backtest/reference.py`, the `readings` line of `scripts/transfer_check.py` | The home model's composite, themes and 20 factor z-scores on 355 monthly decision dates. At home all 27 match; with the 2-year yield file swapped for the 10-year and the MOVE file started four years early, the check named the factors and inputs that were off |
| The whole work path, end to end | everything above, on a clean copy built with `uv sync` | With the home data written as Bloomberg files and the index shaped like `LUACOAS` (month-end values, then daily from 2000-08-15): the target import, the daily reading (the home reading, to the digit), the transfer check (355 of 355 calls, 27 of 27 readings, money within 0.3% of 497 and 378), the notebook from top to bottom and the chart script |

Not run anywhere: the two functions in `scripts/bbg_pull.py` that talk to the terminal (`start_session`, `fetch_history`). They follow Bloomberg's published pattern.

Left for the work machine, in order:

1. Phase 0: preconditions.
2. Phase 1: Jeff confirms every ticker and field on the terminal and the config is edited.
3. Phase 2: the first real pull. If `fetch_history` does not match the installed `blpapi`, fix that one function.
4. Phase 3: the target becomes the Bloomberg index.
5. Phase 4: the inputs come from Bloomberg.
6. Phase 5: look at section 9 with real data.
7. Phase 6: test each block once, on Jeff's word.
8. Phase 7: daily operation.

None of it changes the model. The composite of 20 factors, the rule, the hold and the schedule stay frozen (rules 1, 2 and 4). A candidate factor has no vote. A block that passes its test is put to Jeff, and only he decides whether it joins the model through change control (`docs/model/model_document.md`, section 8). The reason: the second look at 2020 onward is spent, so a changed model has no clean sample left except the forward record.

Do not rewrite what is built. Where a phase finds a defect, fix the smallest thing, add a test for it, and tell Jeff.

After every phase add a dated entry to `docs/work_log.md`: what was done, the test result, what is open. It is the only memory this folder has between sessions.

## The index: Bloomberg US Agg Corporate

Decided by Jeff on 2026-11-26: once on this machine, the ICE index is replaced by the **Bloomberg US Agg Corporate Index**, everywhere. Every index spread comes from it, the corporate part of the Bloomberg US Aggregate. Its OAS is `LUACOAS Index`, confirmed by Jeff on the terminal: quoted in basis points, month-end values from 1989-06-30 and daily values from 2000-08-15. At home the model was built and measured on the ICE BofA US Corporate Index, for one reason: the home machine has no Bloomberg license, and the ICE index is what FRED serves. The ICE index was a stand-in and is not used here at all.

| What | At home (stand-in) | On this machine |
|---|---|---|
| The series the score is judged on (the target) | ICE BofA US Corporate Index OAS, `BAMLC0A0CM` from FRED, daily from 1996-12-31 | `LUACOAS Index`, stored under the id `LUACOAS`, daily from 2000-08-15 |
| Spread duration, yield to worst, par outstanding | None: a constant 7.0 | Statistics of the same index, fields on `LUACTRUU Index` |
| Sector spreads for the candidate factors | None | Sub-indices of the same index (financials, industrials) |
| Index in the notebook's charts and tables | ICE | `LUACOAS`, on its own once the target is switched |
| Index in the README's top chart | ICE, drawn at home | Redrawn from `LUACOAS` and replaced, at the end of Phase 4 |

Nothing on this machine pulls the ICE index: the FRED target feed refuses to run while `input_source` is `bloomberg`.

One thing does not change. The composite's own spread inputs are not index spreads: they are Moody's Baa and Aaa yields (`MOODCBAA Index`, `MOODCAAA Index`), pulled through Bloomberg and measured against Treasury yields. Replacing them with spreads of the Bloomberg index would change the frozen composite. That is not part of this work; it would be a change to the model, for Jeff to decide under change control.

## The pull budget

Jeff's terminal allows about 500,000 pulls in 24 hours and about 5,000 rows per request. How Bloomberg counts a history request is not stated in any public document: guides that quote Bloomberg define a hit as one security and field pair, which would make a full history one hit, but that is unconfirmed. The budget therefore assumes the worst case, one pull per returned value.

| Setting in `config/bloomberg.yaml` | Value | Against the terminal |
|---|---|---|
| `max_points_per_window` | 200,000 in any trailing 24 hours | 40% of 500,000 |
| `max_rows_per_request` | 4,000, with one security and one field per request | 80% of 5,000 |
| `max_requests_per_window` | 500 | |
| Full history: 14 inputs from where the home series begin (1986 at the earliest), 38 other series from 1996-12-31 | at most 428,000 values in 115 requests | three evenings; the script stops itself and resumes the next evening |
| A daily run | about 470 values in 52 requests | under 0.1% |

The pull script already works this way. If you change it, these still hold:

- Every request goes through `bbg_plan.request`: budget check, send, charge, in that order. `BudgetError` is raised before anything is sent, and it ends the run with a message and exit code 0: it is the plan working, not a failure.
- A request is charged what it could have returned, and a request that fails or returns nothing is still charged.
- Never raise a number in `budget:`, never delete or edit `data/bbg/usage_log.csv`, never loop a failed request. One retry of a timed-out request is allowed, and it is charged again.
- The script makes history requests only. If a reference data request is ever added, it is charged one point per security and field.
- Nothing else on this PC may pull through the API with this code: no notebook cell, no test, no second script.

On the terminal, `DAPI <GO>` shows Bloomberg's own description of the limits. If it states a lower number than the table above, stop and tell Jeff.

## The fields: what is pulled and why

Every ticker is a candidate until Jeff confirms it (rule 11). `config/bloomberg.yaml` holds the full list with notes; this is the reasoning.

### Needed to run the model at work (18 series)

| Series | Candidate | Why |
|---|---|---|
| Index OAS, the target | `LUACOAS Index`, `PX_LAST`, bp | The score is judged on the Bloomberg US Agg Corporate Index. At home the ICE index stood in for it |
| Index spread duration | field on `LUACTRUU Index`, found with FLDS | The yardstick uses a constant 7.0. The index's own figure shows how much that matters |
| Index yield to worst | field on `LUACTRUU Index`, or `LUACYW Index` | Needed by block b1 |
| Index par amount outstanding | field on `LUACTRUU Index`, found with FLDS | Needed by block b4 |
| The 17 inputs | 14 tickers in the config; three inputs are differences of those | Same-evening values from one source in place of FRED and Yahoo. Treasury yields are the constant maturity series (`H15T...`), not the generic `USGG...`, because the model was built on constant maturity |

### New candidate factors, tested (14 series, 17 factors, 6 blocks)

Ranked by how likely each is to add something the model does not already hold. The frozen model has no direct read of index valuation, of funding and foreign demand, or of other spread markets, so those are the first three blocks. Blocks b4 to b6 were added in a second pass the same day.

| Rank | Block | Factor | Series | Sign | The reading behind the sign |
|---|---|---|---|---|---|
| 1 | b1 Index valuation (theme A) | A10 Breakeven spread: OAS divided by spread duration | index OAS, index spread duration | -1 | The widening that wipes out a year of carry. A thick cushion has been followed by tighter spreads |
| 2 | b1 | A11 Spread share of yield: OAS divided by yield to worst | index OAS, index yield to worst | -1 | When spread is a small part of the yield, yield buyers are paid by rates and credit has little room |
| 3 | b2 Funding and dollar liquidity (new theme F) | F2, F3 EUR and JPY 5-year basis, 21-day change | `EUBS5 Curncy`, `JYBS5 Curncy` | -1 | A falling basis makes hedged USD credit dearer for the largest foreign buyers and marks dollar funding stress |
| 4 | b2 | F1 10-year swap spread, 21-day change | `USSP10 Curncy` | +1 | Widening swap spreads have gone with bank and funding stress. Weaker since 2008, and the series may end with LIBOR in 2023 |
| 5 | b2 | F4, F5 Financial conditions, level and 21-day change | `BFCIUS Index` | +1, -1 | Same pattern as the VIX factors: easy conditions are complacency, tightening conditions are pressure. The index contains credit spreads and its early history was back-filled |
| 6 | b3 Cross-market relative value (theme C) | C10 Corporate less MBS OAS | `LUMSOAS Index` | -1 | The largest competing spread product for the same buyers. Corporates cheap against MBS draw money |
| 7 | b3 | C11 USD less EUR corporate OAS | `LECPOAS Index` | -1 | USD credit cheap against EUR draws global buyers and reverse yankee issuance |
| 8 | b3 | C12 Financials less industrials OAS, 21-day change | sub-index tickers, found with `IN <GO>` | +1 | Banks have led the credit cycle. The frozen model has it only through equity (D3) |
| 9 | b4 Supply (new theme S) | S1 Net supply: index par outstanding, 63-day growth | index statistic, found with FLDS | +1 | Heavy net issuance entering the index has to be absorbed. One factor carries the whole theme |
| 10 | b5 Short-term credit and securitized stress (theme B) | B6, B7 Commercial paper quality spread, level and 21-day change | A2/P2 less AA 30-day rates, from FRED | -1, +1 | The front end of corporate credit. Same pattern as the VIX factors |
| 11 | b5 | B8 2-year swap spread, 21-day change | `USSP2 Curncy` | +1 | The classic funding gauge. Same LIBOR caveat as the 10-year |
| 12 | b5 | B9 CMBS OAS, 21-day change | Bloomberg US CMBS index OAS, found with `IN <GO>` | +1 | Real estate credit led in 2007, 2020 and 2023 |
| 13 | b6 Credit cycle (new theme G), run last | G1 Bank lending standards, 6-month change | Fed loan officer survey, from FRED | +1 | More banks tightening than six months ago is credit getting harder to get. A change, like the model's other stress factors; six months because the survey's quarter-to-quarter change is close to noise |
| 14 | b6 | G2 Jobless claims, 13-week change | 4-week average of initial claims, from FRED | +1 | The fastest read on the labour cycle. Its input is revised |

Signs and weights were fixed at home on 2026-11-26 before any Bloomberg value was seen. They follow the frozen model's convention: a level is valuation (high is cheap, sign -1), a 21-day change is momentum (rising stress, sign +1). They are not searched, in either direction. Jeff may strike a factor before a block's run; nobody may change one after.

### From FRED, not Bloomberg (4 series)

The four inputs of B6, B7, G1 and G2 are `fred_series:` in the config and come through the model's own FRED provider, with no terminal and no pull budget. Measured at home on 2026-11-26 against FRED's vintage records:

| Series | Published | Revised after publication |
|---|---|---|
| Commercial paper rates (`RIFSPPNA2P2D30NB`, `RIFSPPNAAD30NB`) | Next day; daily from 1997-01-02, no value on days with too few trades | No (370 dates checked, none changed) |
| Bank lending standards (`DRTSCILM`) | Quarterly, 34 days after the quarter's first day at the median, 46 at most; used after 50 | No, since 2010 |
| Jobless claims (`IC4WSA`) | Weekly, 5 days after its date; used after 7 | Yes. Mean change 11,500 on a level near 230,000, and FRED keeps vintages only from 2009-05 |

So G2 is tested on values that were partly not known at the time. That is why b6 runs last and why the report of b6 must say so. If FRED may not be used from the work network, each entry names a Bloomberg ticker to confirm in its place (`bbg_fallback`); the commercial paper rates have none listed and their tickers must be found.

### Shown only (24 series, 24 display factors)

Histories that start too late for a ten-year z-score before 2007, or readings with no agreed sign. They are shown with a z-score in the notebook, build a forward record, and are dropped if they show nothing.

- Credit derivatives: CDX IG and CDX HY 5-year, CDX IG less index OAS, CDX IG less iTraxx Main, CDX IG option volatility, large-bank CDS.
- ETF technicals on `LQD US Equity`: premium to net asset value, growth in shares outstanding, short interest.
- Liquidity and positioning: Bloomberg Treasury liquidity index, Fed balance sheet growth, primary dealer corporate positions, leveraged loan price.
- Equity options: SKEW, VVIX, put/call ratio.
- Rates: 30-year swap spread, swaption volatility, forward inflation swap.
- Macro and fundamentals: Citi and Bloomberg economic surprise, S&P 500 net debt to EBITDA, forward EPS, bankruptcy index.

### Considered and left out

| Series | Why not |
|---|---|
| OAS by rating and maturity, high yield, Euro high yield, EM corporates | The same ideas were tested on ICE data as challenger c3 on 2026-11-24 and rejected (`research/11_ice_factors.md`). The Bloomberg versions would be a second run of a rejected test |
| News and policy uncertainty | Tested as c4 and rejected (`research/12_news.md`) |
| LIBOR-OIS, FRA-OIS, TED spread | Ended with LIBOR |
| Fund flows, new issue volume | No standard daily series on a normal seat. Net supply is read from the index (b4) and flows from the ETF (shown only) |
| Macro releases beyond the two in b6 | Revised, and need point-in-time release dates. A separate piece of work |
| BB less BBB OAS, CDX HY to IG ratio | Same family as the factors rejected as c3 |
| Index dollar price, excess return momentum, 3m10y curve, fed funds futures path | Duplicates of factors already in the model or in b1 |
| Term premium estimates | Re-estimated model output: history is not what was known then |
| Equity earnings yield less corporate yield; AAII, CFTC positioning | No agreed sign, or weak link to IG |
| Dollar, oil, copper | No credit-specific reading, and free elsewhere |
| Intraday or tick data, bulk fields, index constituents | The budget has no room for them and the model has no use |

## Phase 0. Preconditions

```powershell
.venv\Scripts\python.exe --version
.venv\Scripts\python.exe -m pytest -rs
.venv\Scripts\python.exe -c "import blpapi; print(blpapi.__version__)"
.venv\Scripts\python.exe scripts\bbg_pull.py usage
.venv\Scripts\python.exe scripts\bbg_pull.py ping
Select-String -Path config\settings.yaml -Pattern "^input_source"
git status --short
```

Expect Python 3.12 or 3.13, the test result of Part 1 of the handoff with no failure, a blpapi version number, `charged in the last 24 hours: 0 of 200,000 values, 0 of 500 requests`, `the terminal answered: a session opened and closed. No data was requested and nothing was charged.`, `input_source: bloomberg`, and nothing from `git status`. Stop if the setting reads `home`: Part 2 of the handoff was skipped, and a reading would reach for FRED and Yahoo Finance.

- `blpapi` is not found: it is not installed by `uv sync` and is not in `uv.lock`, on purpose. Jeff installs it by hand, the way `Bloomberg.MD` in this folder describes (it also holds the proxy settings this machine needs). Do not install it any other way, do not add it to `pyproject.toml`, and stop if `Bloomberg.MD` is not in the folder.
- Once `blpapi` is installed, never run a plain `uv sync` in this folder again: it removes every package that is not in `uv.lock`, and `blpapi` is not. If the environment ever has to be synced, use `uv sync --inexact`, then check `import blpapi` again.

- The terminal must be running and logged in on this PC: the pull talks to it through the local desktop API. Stop if the terminal is on another machine.

## Phase 1. Confirm every ticker and field (Jeff, at the terminal)

For each entry of `series:` in `config/bloomberg.yaml`, in file order:

1. `<ticker> DES <GO>`: it exists and is what the note says.
2. `FLDS <GO>` on it: the field exists; note its unit.
3. `GP <GO>`: the first date with a value, and the date from which values are daily.
4. Edit the entry: correct `ticker`, `field`, `scale` and `range` (stored unit is percent for spreads and yields, so basis points need `scale: 0.01`), then set `confirmed: true`.

Entries that need a search, not a check:

- `BBG_IG_OASD`, `BBG_IG_YTW`, `BBG_IG_PAR`: on `LUACTRUU Index` run FLDS and search "spread duration", "yield to worst" and "amount outstanding". If a field exists only as a current value with no history, look for a statistics ticker of the same index instead.
- `BBG_FIN_OAS`, `BBG_IND_OAS`, `BBG_CMBS_OAS`: `IN <GO>`, the Financial Institutions and Industrial sub-indices of US Corporate and the US CMBS index, and their OAS tickers.
- `BBG_BANK_CDS`, `BBG_LOAN_PX`, `BBG_DEALER_CORP`: no ticker is given. Search the terminal; leave unconfirmed if nothing standard exists.
- Entries whose note says to set the range from what the field returns: look at the full history with GP first, then write a range that holds it with room.
- `BBG_SWAP_SPREAD10`, `BBG_SWAP_SPREAD2`, `BBG_SWAP_SPREAD30`: confirm values continue after 2023-06-30. If they stop, leave `confirmed: false` and tell Jeff: joining two series is his decision.
- Two fields of one security (`LQD US Equity`, `SPX Index`, `LUACTRUU Index`) are separate entries and separate requests.

A series that cannot be found stays `confirmed: false`. Do not guess a replacement. The pull skips it by name, its block is not run in Phase 6, and the notebook says what is missing.

Six entries were confirmed by Jeff on the terminal on 2026-11-26 and say so in a `checked:` note: the index OAS (`LUACOAS Index`: month-end values from 1989-06-30, daily from 2000-08-15, the three anchor values exact), the 2, 10, 20 and 30-year Treasury yields (daily back to the 1970s or earlier) and the 10-year inflation-indexed yield (`H15X10YR Index`, from 2003-03-31, three months after the home series).

When an entry is confirmed, write `checked: "<who, where, date: what was seen>"` beside `confirmed: true`. A test fails for a confirmed entry with no such note.

Accept when the target and every `role: input` entry is confirmed, Jeff has said which other entries stay unconfirmed, and the tests pass. Commit: `Bloomberg tickers and fields confirmed on the terminal`.

## Phase 2. The first pull

```powershell
.venv\Scripts\python.exe scripts\bbg_pull.py verify
```

It asks each confirmed series for its last 10 days, stores nothing, and prints one row per series: status, last date, last value in the stored unit. Unconfirmed series are listed as skipped.

- An error from inside `start_session` or `fetch_history`: the installed `blpapi` differs from the published pattern. Fix only that function, show Jeff what differed, and do not touch `ig_oas/data/bbg_plan.py` to make it fit.
- `FAILED: ... outside the plausible range`: the unit or the scale is wrong for that series. Back to Phase 1 for it. Never widen a range to make a pull pass without looking at the values on the terminal.
- A message from Bloomberg about limits or entitlements: stop. Do not retry.

Then the history, target first:

```powershell
.venv\Scripts\python.exe scripts\bbg_pull.py backfill target
.venv\Scripts\python.exe scripts\bbg_pull.py backfill
```

The second command stops itself at the budget and says when to run again. It takes three evenings with every series confirmed. A rerun asks only for what is not stored.

Each of the 14 input series is pulled from the date its home series begins, and no earlier than 1986-01-02, where the model's panel starts. Two reasons: a z-score looks back ten years, so the composite of 1997 needs inputs from 1987; and a series longer than the home one would give the model readings the frozen model never had. A status of `LATE START: begins <date>, the home series begins <date>` means Bloomberg's history of that series is shorter than the home one. The data is stored all the same, but the composite built from it will differ from the home model for ten years after that first date. Tell Jeff which series and from when; the transfer check in Phase 4 shows what it costs.

The pull stores values through yesterday and never a value for today. A stored value is never overwritten, so a value read before the close would be kept as that day's close for good.

Accept when:

- `verify` shows `ok` on every confirmed series;
- the target's three anchors read back within 1bp from `data\bbg\BBG_IG_OAS.parquet`: 0.80 on 2024-12-31, about 0.80 on 2026-09-30, 0.90 on 2026-10-30;
- `bbg_pull.py usage` never shows more than 200,000 values;
- `git status --short data` prints nothing.

Commit only if `scripts/bbg_pull.py` had to change: `Bloomberg call fixed to match the installed blpapi`.

## Phase 3. The target becomes the Bloomberg US Agg Corporate Index (changes an input of the rule: ask Jeff first)

1. The index history is known (Jeff, on the terminal, 2026-11-26): `LUACOAS Index` has month-end values from 1989-06-30 and daily values from 2000-08-15. The model works on daily values, so the code uses the daily part only (`bbg_store.daily_part`): the month-end years are pulled and stored under `data\bbg\` but never reach the target store. So on this machine money can be measured on the index from 2000-12 (a 63-day trend comes first), not from 1997-05. The score itself is not affected: it is built from the 17 inputs, which go back to 1986. Step 3 prints the first date of the target store: stop if it is not within a week of 2000-08-15, or if a gap is listed.
2. Change these together, in one commit. `input_source` is already `bloomberg` (Part 2 of the handoff).

   | File | Change |
   |---|---|
   | `config/score.yaml` | `target: LUACOAS`. Replace the comment on that line with `Bloomberg US Agg Corporate Index OAS (LUACOAS Index); built at home on the ICE index` |
   | `tests/test_score_config.py` | In `test_score_config_values`, the target id `"BAMLC0A0CM"` becomes `"LUACOAS"`. Nothing else in that file. `config/target_pin.json` is not touched: it pins the home history, and its test is reported as skipped here |
   | `docs/model/data_register.md` | The row `BAMLC0A0CM` becomes: `LUACOAS`; Bloomberg US Agg Corporate Index option-adjusted spread; Bloomberg, through the desktop API (`LUACOAS Index`); not a model input, it measures the money a score makes and feeds the index-only cross-check; target store on the terminal PC. `tests/test_data_register.py` fails until this row names the new target |
   | `README.md` | The sentence that begins "It is measured on the ICE BofA US Corporate Index today" becomes: `It is measured on the Bloomberg US Agg Corporate Index (LUACOAS Index).` |
   | `README.md`, the top chart | Redrawn from the Bloomberg index and replaced at the end of Phase 4, once the inputs are in. Its title line then names the Bloomberg US Agg Corporate Index on its own |
   | `README.md`, "Track Record" | After the sentence that defines the yardstick add: `The figures below were measured on the ICE BofA US Corporate Index, on which the model was built. The Bloomberg US Agg Corporate Index is daily from 2000-08-15; on it the same rule gives <first-of-month>bp a year on the first trading day of the month and <phase mean>bp averaged over the 21 decision days, 2000-12 to 2019-12, against 497 and 378 on the ICE index over the same years.` Fill the two numbers from the two `money a year` lines of `scripts\transfer_check.py` in Phase 4. No other number in that section changes: they are the committed evidence |
   | `notebook/IG_score_details.ipynb`, markdown cells | Where the text gives 1997-05 as the start of the history or of the development sample, write 2000-12, the first month the Bloomberg index can be measured. Where the opening cells say the data comes from FRED and Yahoo Finance, write that it comes from Bloomberg, pulled by `scripts\bbg_pull.py`. The chart titles, table labels and source columns already show both on their own. Leave the sentences that describe the committed evidence in `research/09_six_month.md` as they are |
   | `README.md`, "Setup" and "Usage" | They describe the home sources. Rewrite steps 5 and 6 of Setup and the "Daily reading" paragraph for this machine: no FRED key is needed for the model, `blpapi` is installed as `Bloomberg.MD` says, and the daily reading is `scripts\bbg_pull.py daily` followed by `scripts\score_today.py` |
   | `README.md`, "Data sources" | No change: it already says every input comes from Bloomberg on a machine with a terminal |
   | `docs/model/model_document.md`, section 10 | Mark items 1 and 2 done with the date, the first date of the Bloomberg history and the two transfer-check money figures |

   Search the folder for `ICE` and `BAMLC0A0CM` afterwards. What may remain: the reports under `research/` (records, never edited), `config/target_pin.json`, `config/snapshot_manifest.json`, the test that reads the pin, the Track Record sentence above, and sentences that say the model was built on the ICE index at home. Anything that says the model is measured on ICE today is a miss.
3. Fill the target store:

   ```powershell
   .venv\Scripts\python.exe scripts\target_import.py bloomberg
   ```

   It appends `BBG_IG_OAS` to the target store under the id `LUACOAS` and prints the count, the first and last date and any gap. The code refuses to append Bloomberg values under any other id.
4. Run the tests. Expect the same counts as before with no failure: the register test and the configuration test now check the new id.
5. Go on to Phase 4 before running the transfer check: it needs the inputs too. The two README numbers of step 2 are filled in there, and the commit is made at the end of Phase 4.

## Phase 4. The inputs from Bloomberg

Already wired: with `input_source: bloomberg` the 17 inputs are read from `data\bbg\` through the `bbg:` keys of `config/series_map.yaml`, FRED is not asked for a key, and `T10Y2Y`, `T10YIE` and `DFF` are built from the pulled series as FRED defines them. `BBG_MOVE` is pulled from 2002-11-12, the home start date.

```powershell
.venv\Scripts\python.exe scripts\transfer_check.py
.venv\Scripts\python.exe scripts\score_today.py
```

The transfer check prints four lines: `score`, `readings` and two `money a year` lines. Accept when the score line says `PASS` (97% or more of the monthly decision dates), the readings line says `PASS`, both money lines say `PASS` (within 20% of 497 and 378, the home figures for 2000-12 to 2019-12, the years the Bloomberg index covers daily), and `score_today.py` prints a full reading. Stop on `STOP` or `not run`: the Bloomberg inputs differ from the home inputs in a way that matters.

The readings line is how a wrong input is found. It compares this machine's composite, six themes and 20 factor z-scores with the home model's on the same 355 dates, and on `CHECK` it lists each reading that is off, worst first, with the factor's name and its inputs: for example `E6 Policy priced (inputs: DGS2, EFFR, DFF): within tolerance on 22% of 355 dates`. Take the first factor line (not a theme, not the composite: those only follow from it), look up its inputs in `config/series_map.yaml` to get the Bloomberg series, and check that series on the terminal against its note in `config/bloomberg.yaml`: the ticker, the field, the unit and the first date. `dates with a value here but not at home` means the Bloomberg series begins earlier than the home one; `at home but not here` means it begins later or has a gap. Fix the entry, pull that series again and rerun. Show Jeff what was wrong; never adjust a series to make the check pass.

`MissingInputError: no Bloomberg data for <series>`: that input was not pulled. Confirm it in Phase 1 and run `backfill input`.

Spread duration: with `BBG_IG_OASD` stored, report to Jeff the money yardstick over the overlap with the index's own spread duration beside the constant 7.0. Replacing 7.0 in `config/score.yaml` is a change to the rule and is his decision.

Fill the two numbers left open in `README.md` (Phase 3, step 2) from the two `money a year` lines above.

Redraw the README's three charts, now that the target and the inputs are Bloomberg's:

```powershell
.venv\Scripts\python.exe scripts\readme_charts.py
```

It writes one page per chart under `runs\readme\`. Open each page in a browser, click the camera button at the top right of the chart, and move the three png files into `assets\readme\`, replacing the home images. The top chart's subtitle must read `Top: Bloomberg US Agg Corporate Index OAS`.

Commit: `Target and inputs from Bloomberg`.

## Phase 5. Section 9 with real data

```powershell
.venv\Scripts\jupyter-nbconvert.exe --to html --execute notebook\IG_score_details.ipynb --output-dir runs --output IG_score_details.html
```

Section 9 is built. With Bloomberg data present, 9.1 shows first and last dates for every pulled series, the block charts fill in, and 9.9 draws the composite each complete block would give. The FRED candidates need a FRED key in `.env`; without one the section says so and shows the Bloomberg candidates alone. If FRED may not be used from the work network, each FRED entry in the config names a Bloomberg ticker to confirm in its place; reading it from `data\bbg\` is a small change to `candidates.load` and needs Jeff's word.

Accept when the notebook runs top to bottom, sections 1 to 8 show the same numbers as `score_today.py`, and Jeff has looked at section 9. Nothing to commit: the notebook is committed without outputs.

**The README charts.** `README.md` shows three images from `assets\readme\`, drawn by `scripts\readme_charts.py`: the model's call against the index OAS, the composite by theme and the composite by factor. They were replaced in Phase 4. Redraw them the same way whenever Jeff asks: run the script, open each page under `runs\readme\`, click the camera button, and move the png files into `assets\readme\`. A factor that joins the model appears in the factor chart on its own. To show a block of candidate factors in the README, add one line to `CHARTS` in that script (the script says how) and one image line to the README section "Where the factors stand".

## Phase 6. Test each block once (only when Jeff says so)

Each block is one change under change control. Its definition and the result that rejects it are in `config/bloomberg.yaml`, committed before any run. These are the seventh to twelfth looks at the development sample: five challengers on 2026-11-24 and the neutral zone on 2026-11-26 came first. Six blocks judged on one crisis: a single pass is weak evidence.

```powershell
.venv\Scripts\python.exe -I research\p14_bloomberg.py check b1
.venv\Scripts\python.exe -I research\p14_bloomberg.py dev b1
```

- `check` loads the block's data and prints each factor's first reading, or the reasons the block is not ready. It measures no money and writes nothing. Run it freely.
- `dev` is the test. It runs once per block: the section it appends to `research/14_bloomberg.md` is the guard, and the script refuses a second run. Never delete a section, never copy the script, never compute a block's money any other way.
- A block is not ready when a series is unconfirmed or missing, or when a factor's first z-score is after 2007-01-02 (it cannot be judged over 2007 to 2009). Jeff may strike such a factor from the block in a commit of its own before the run. Nobody changes a sign, a weight or the rule.
- Before scoring a block the script checks that the frozen composite reproduces the committed money figures for the window the index covers: 344 and 436 exactly where the frozen snapshot is present, and within 20% of 378 and 497 on this machine, where the index is daily from 2000-08-15. `STOP` means nothing was written.
- Order: b1 to b5. b6 was run at home on 2026-11-26, on the frozen snapshot, and rejected (311 against 344); its section is in `research/14_bloomberg.md`, so the script refuses to run it again.
- No figure for 2020 onward is computed, printed or plotted for any block, pass or fail.

A block is rejected unless all four hold:

| Condition | Meaning |
|---|---|
| 1. Whole window | Money a year, mean over the 21 decision-day phases, above the frozen composite's |
| 2. Difference test | p at or below 0.05: the block's disagreements with the frozen model are better timed than the same path displaced in time |
| 3. Outside 2007 to 2009 | Phase mean above the frozen composite's |
| 4. 2007 to 2009 | At least 75% of the frozen composite's money in those years |

After a run:

- Rejected: nothing changes. Add one row to the table in `docs/model/model_document.md`, section 11. The block stays in the notebook.
- Passed: stop and tell Jeff. Nothing joins the model on a pass. If he decides to add the block, that is a change to the composite under section 8 of the model document, made in one commit that also changes `config/factors.yaml`, `config/composite_pin.json` and the identity test, with the reason. The pass was found in sample, so the forward record is the only clean evidence either way.

Commit after each block: `Block <name> tested: <verdict>`, with `research/14_bloomberg.md`.

Block b5 needs the FRED commercial paper rates as well as two Bloomberg series, so it is run here once those are pulled.

## Phase 7. Daily operation

Each morning, or at any time of day, on the terminal PC:

```powershell
.venv\Scripts\python.exe scripts\bbg_pull.py daily
.venv\Scripts\python.exe scripts\score_today.py
```

The pull takes values through yesterday, so the reading is for the last completed trading day. That is in time for the rule: a call made on a decision date takes effect at the close of the next trading day. Accept when each morning's reading is for the previous trading day, the history gains one row per date, and `bbg_pull.py usage` stays near 470 values a day. A restated value is never overwritten: it is logged in `data\bbg\restatements.csv` and the pull prints the count. Show Jeff any restatement of an input or of the target.

**This machine holds the record.** The run history, the forward record and the log of submitted scores start here; the home machine's did not come along. Right after the first full reading Jeff logs the submission that is in force, once: `.venv\Scripts\python.exe scripts\submit_score.py <score> --reason "standing call, in force since <date>"`. The script takes the date of the reading, so the record of what was submitted starts on that day. After that he logs a submission whenever he sends one.

## What to give Jeff after each phase

```text
Phase <n> report
- Done: <one line per step>
- Tests: <n> passed, <n> skipped, <n> failed
- Pulled in the last 24 hours: <values> of 200,000, <requests> of 500
- Series left unconfirmed or failing: <ids and reasons, or none>
- Differences from copilot-implement.md: <each one, or none>
- Waiting on Jeff: <decisions, or none>
```

## Stop and ask Jeff

- Any ticker, field or unit that does not match its note.
- Any message from Bloomberg about limits or entitlements. Do not retry.
- Daily index OAS values that begin after 1997-05-01.
- `STOP` or `not run` from `scripts/transfer_check.py`.
- A test that fails. Never edit a pin, a record or a test to make it pass, apart from the target id named in Phase 3.
- Anything that would change `config/score.yaml`, `config/factors.yaml`, a budget number, a sign or a weight.
- Any wish to look at 2020 onward for a candidate.
