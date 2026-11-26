# Work machine handoff: six-month IG score

For the coding assistant on Jeff's work PC (GitHub Copilot) and for Jeff. A reader with only this folder can work from this file. The rules that are never broken are in `.github/copilot-instructions.md`.

The move is one way. Once this folder is on the work PC it is the model: it does not go back to the home machine, and nobody there will work on it again. Whatever is found here is fixed here, and `docs/work_log.md` is kept up to date so the next session knows where things stand.

Refreshed 2026-11-26. Parts 1 and 2 were run that day on a clean copy unpacked from a zip of this repo, on Windows, with uv on Python 3.12.12. The model was built on Python 3.13.17, and the full test suite, the byte-exact check of the composite included, passes on both. Part 3 cannot be run at home: there is no Bloomberg terminal there.

## For Jeff: getting the folder onto the work PC

1. On the repo's GitHub page choose Code, then Download ZIP.
2. Unpack it to a short path on a local disk that is not synced or backed up to a cloud drive or a network share, for example `C:\ig`. Two reasons. The Python environment holds file paths up to 161 characters below this folder, and Windows stops at 260 unless long paths are switched on. And `data\` will hold the pulled series, files that change every day and that a sync tool would keep uploading.
3. Open the folder that directly holds `README.md` and `pyproject.toml` as the workspace in the editor where Copilot runs. Unpacking often leaves it one level down, inside a folder of the same name.
4. In Copilot chat choose agent mode and paste this:

```text
Read .github/copilot-instructions.md, docs/work_log.md and docs/work_machine_handoff.md in full before doing anything. Then carry out Part 1 of the handoff, one step at a time: run each command in the terminal, compare what it prints with what the document says to expect, and stop at the first difference and show it to me. When Part 1 is done, give me the install report described at its end and add an entry to docs/work_log.md. Do not start Part 2 or Part 3.
```

5. Stay nearby: the assistant asks before it runs a command. Parts 2 and 3 start only when you say so.

## For the assistant: what this folder is

One model. It produces a score for USD investment grade credit for the firm's multi-factor global model: -1 (index spreads expected wider), 0 (neutral), +1 (expected tighter). Funds tilt on it; each PM sizes the tilt.

- The model outputs -1 or +1. A 0, or any other departure, is Jeff's override and is logged with a reason.
- Engine: a frozen composite of 20 factors in six themes, built from 17 daily market series. Nothing is fitted.
- Rule: on the first trading day of each month the call is -1 if the composite is above zero, otherwise +1. A score must stand for three decision dates. It takes effect at the close of the next trading day.
- Yardstick: the money the score makes per unit of tilt (carry less 7.0 times the change in index OAS), not a hit rate.
- Evidence: 344bp a year on average over the 21 possible decision days in 1997 to 2019, against 144 for a permanent overweight; 334 on the single look at 2020 to 2026. Most of the edge over a permanent overweight was made in 2007 to 2009. It does not predict three or six month direction with proven accuracy.

This copy came from a zip download. It holds every file that is in version control and nothing else:

| Not in the zip | Why | How it appears here |
|---|---|---|
| Git history | A zip carries one snapshot | Part 1 step 6 starts a local repository. Commit hashes quoted in other documents (`6dad694`, `3f3766e`) cannot be looked up here |
| `.venv\` | Never in git | Part 1 step 3 builds it |
| `.env` (the FRED API key) | A secret | Optional, see Part 2. Typed by Jeff |
| `data\cache\`, `runs\` | Pulled data and run history, never in git | Written by the first daily reading |
| `records\` (submitted scores, skipped decisions, tripwires) | Each machine's own record, never in git | Created by the scripts the first time there is something to log |
| `data\target\` (the index history) | A data file, never in git | Part 3 fills it with the Bloomberg index |
| `data\snapshots\` (the frozen research panel) | A data file, never in git | It stays at home. Tests that need it are reported as skipped, and `research\p9_six_month.py` cannot run here |

Which documents to trust:

- Current: `README.md`, `docs/model/model_document.md` (the rule, the evidence, the limits, change control), `docs/model/data_register.md` (every input), `research/09_six_month.md` to `research/13_schedule.md` (evidence, written once), `copilot-implement.md` (the Bloomberg work).
- The reports and the frozen configuration name a review and design documents (`SIX_MONTH_REVIEW.md`, `docs/superpowers/specs/...`) that are not in this folder. They stayed at home; `docs/model/model_document.md` says what they established.

## Part 1. Install and verify

Goal: the environment is built from the pinned versions and the tests give the expected result. This part needs no key, no data and no terminal, and nothing but `uv` uses the network.

How to run it: Windows PowerShell, from the folder that holds `pyproject.toml`, one command at a time. Do not activate the environment; call `.venv\Scripts\python.exe` by its path every time. When the output differs from what a step expects, stop and show Jeff. Do not repair anything on your own, and see "When something differs" at the end.

### Step 1. Confirm the folder

```powershell
Get-Location
Test-Path pyproject.toml, uv.lock, config\composite_pin.json, .github\copilot-instructions.md
Test-Path .venv, .env, data, runs
```

Expect four `True`, then four `False`. Stop if the path printed first is longer than 80 characters or lies under OneDrive, SharePoint, Dropbox or a network drive: ask Jeff to move the folder now, because the environment must be rebuilt if the folder moves later.

### Step 2. Confirm uv

```powershell
uv --version
```

Expect a version number. Stop if `uv` is not found: ask Jeff.

### Step 3. Build the environment

```powershell
uv sync
.venv\Scripts\python.exe --version
```

One command creates `.venv` and installs everything. Expect lines of this shape, then one `+ name==version` line per package (about half a minute at home):

```text
Using CPython 3.12.13
Creating virtual environment at: .venv
Resolved 121 packages in 1ms
Installed 118 packages in 12.89s
```

Then expect `Python 3.12.` or `Python 3.13.` followed by a patch number. Either is right: the package is limited to those two versions.

On this machine uv takes packages from the firm's own index, not from PyPI. That is already set up outside this folder: do not add an index, a proxy or a certificate setting here. With a different index uv resolves again and rewrites `uv.lock` to point at it. That is expected, and the versions stay the same: 121 packages, every one pinned. Rehearsed at home with a second index: same packages, same versions.

Stop on any error. Never change a version in `pyproject.toml`, never edit `uv.lock` by hand, never add `--trusted-host` or `--allow-insecure-host`, never switch off certificate checks. If one pinned version is not on the firm's index, tell Jeff which one: the evidence was produced with exactly these versions.

### Step 4. Check the packages

```powershell
uv pip check
```

Expect `All installed packages are compatible`. The environment holds no `pip` of its own, which is normal for uv: `.venv\Scripts\python.exe -m pip` answers `No module named pip`.

The Bloomberg library (`blpapi`) is not installed by this part and is not in `uv.lock`. It is installed by hand in Part 3, the way `Bloomberg.MD` describes.

### Step 5. Run the tests

```powershell
.venv\Scripts\python.exe -m pytest -rs
```

Expect the last line to read `195 passed, 7 skipped` (about a minute), with these seven reasons above it:

- five times `snapshot 2026-11-08 is not on this machine, so this control did not run`
- once `the target store is not on this machine, so this control did not run`
- once `no .env values on this machine, so there is nothing to look for`

A skipped test means that control did not run on this machine. Any failure, or any other count, is a stop. `test_the_composite_definition_matches_its_pin` is among the tests that passed: it proves the factor list, signs, weights and transforms here are the frozen ones.

### Step 6. Start a local repository

Skip this step if `git --version` fails, and say so in the report.

```powershell
git --version
git init
git add -A
git status --short data runs .venv .env
git commit -q -m "Import of the home repository as downloaded"
git log --oneline
```

Expect `git status` to print nothing (none of those paths may be staged) and `git log` to print one line. Warnings about line endings are not errors. If git asks who you are, stop and ask Jeff. Do not add a remote or push unless Jeff says so; `Github.MD` holds how.

### Step 7. The install report

Give Jeff exactly this, filled in, then stop and wait:

```text
Install report
- Folder: <path> (<number> characters)
- Python: <version>, as chosen by uv
- Packages: <number> installed; uv.lock rewritten for the firm's index: <yes or no>; uv pip check: <its output>
- Tests: <n> passed, <n> skipped, <n> failed; the seven skip reasons match the handoff: <yes or no>
- Git: <one commit made | not installed | skipped because ...>
- Differences from the handoff: <each one, or none>
```

Part 1 is done when the report shows 195 passed, 7 skipped, 0 failed and no difference.

## Part 2. Switch this machine to Bloomberg data (before anything is pulled)

On this machine nothing is pulled from Yahoo Finance, and the model's inputs do not come from FRED. Those are the home sources. One setting turns them off, and it is set before any script that could reach them is run.

### Step 1. The setting

In `config\settings.yaml` change `input_source: home` to `input_source: bloomberg`. Nothing else in that file changes.

### Step 2. Check that no home source can be reached

```powershell
Select-String -Path config\settings.yaml -Pattern "^input_source"
.venv\Scripts\python.exe -m pytest -rs
.venv\Scripts\python.exe scripts\score_today.py
```

Expect `input_source: bloomberg`, the same test result as in Part 1, and this one line from the last command:

```text
NO READING: input_source is bloomberg but the target in config/score.yaml is BAMLC0A0CM, not LUACOAS: switch the target first (copilot-implement.md, Phase 3). Nothing was logged or recorded.
```

That line is the proof: the script stopped before it asked any source for anything. A reading is possible only after Part 3 has pulled the Bloomberg series.

### Step 3. Commit

```powershell
git commit -am "Data source set to Bloomberg"
```

### What the setting guarantees

- **Yahoo Finance: never.** The four index series it supplied at home (S&P 500, Russell 2000, KBW Bank, MOVE) come from Bloomberg files. The Yahoo code refuses to run while the setting is `bloomberg` (`ig_oas/data/providers/yfinance_provider.py`), and a test fails if the inputs ever reach for it. Never set the value back to `home` here, never call `yfinance`, and never add a Yahoo ticker as a fall-back.
- **FRED: not for the model.** The 17 inputs and the target are read only from `data\bbg\`.
- **FRED, one optional use.** Four candidate series in section 9 of the notebook (commercial paper rates, bank lending standards, jobless claims) come from FRED, and only if a FRED key is in `.env`. Without a key nothing is pulled from FRED and section 9 says so. Whether to add the key is Jeff's decision:

  ```powershell
  Copy-Item .env.example .env
  notepad .env
  ```

  Jeff types his FRED key after `FRED_API_KEY=`, saves and closes Notepad. The assistant never asks for the key in chat, never prints or opens `.env` afterwards, and never creates it with `echo` or `>`: Windows PowerShell writes such a file as UTF-16, which the loader cannot read.

From its first reading on, this machine holds the record: the run history, the forward record and the log of submitted scores. The home machine's logs did not come along. After the first full reading here (`copilot-implement.md`, Phase 7) Jeff logs his standing submission once, so the record starts with what is actually in force.

## Part 3. Bloomberg (only when Jeff says so; needs the terminal)

Why: the score is judged on the OAS of the Bloomberg US Agg Corporate Index (`LUACOAS Index`), and the home model measures money on the ICE index as a stand-in. On this machine every index spread comes from the Bloomberg index and the ICE index is not used. Bloomberg has every input for a day by the next morning, which FRED does not. And the terminal holds series the home model cannot get, which enter as candidate factors with no vote.

All of it is in `copilot-implement.md`, phase by phase, with an acceptance check and a stop condition for each: the pull and its budget, the tickers Jeff confirms at the terminal, the target, the 17 inputs, section 9 of the notebook and the one test each block of candidates gets. The code is already here and tested without a terminal: the pull (`scripts/bbg_pull.py`), the switch that reads the inputs and the target from the pulled files, section 9 and the block test. What is left is the work that needs the terminal. The two functions that talk to it have never been run. The Bloomberg tickers named in this repo are candidates from memory or from third parties. Jeff confirmed six on the terminal on 2026-11-26 (the index OAS, four Treasury yields and the 10-year inflation-indexed yield); the rest are unconfirmed.

## Ask Jeff before

- Starting Part 2 or Part 3, and before each step of Part 3 that says so.
- Any Bloomberg entitlement question.
- Any change to the rule: `config/score.yaml`, `config/factors.yaml`, the hold, the schedule, the target series or the spread duration.
- Any change to a budget number, a sign, a weight or the rejection rule in `config/bloomberg.yaml`.
- Installing or changing any package version, and any proxy or certificate setting.
- Logging a submitted score: `scripts\submit_score.py` records what Jeff sent, on his word only.
- Putting any new data file into git, adding a remote, pushing or merging.

## Do not touch

- `research/09_six_month.md` to `research/13_schedule.md`: each section is written once. The scripts refuse a second run.
- The composite: the pins in `config/composite_pin.json` and `config/target_pin.json` are never regenerated to make a test pass.
- The hold (3), the first-trading-day schedule, the 63-day trend, the factor list and the one-day delay of record. They were fixed before measurement.
- `records/score_log.csv`, `records/gate_log.csv` (created the first time a decision is skipped) and `records/tripwire_log.csv` (created the first time a tripwire fires): appended by the scripts, never edited.
- Data: nothing under `data/` or `runs/` goes into git or to a remote.

## When something differs

Stop, show Jeff the command and its full output, and name the step.

Not met at home, but likely on a work network:

| What you see | What it means | What to do |
|---|---|---|
| `uv` cannot connect, or reports a certificate error | uv on this machine is not reaching the firm's package index | Ask Jeff. Never switch off certificate checks |
| `uv sync` says no version of a package satisfies a pin | The firm's index does not hold that exact version | Tell Jeff which package and version. Do not loosen the pin |
| `uv sync` says no interpreter satisfies `>=3.12,<3.14` | This machine has neither Python 3.12 nor 3.13 | Ask Jeff |
| `No module named pip` | An environment built by uv holds no pip. That is normal | Use `uv pip ...` where a pip command is needed |
| `uv sync` fails on a file it cannot create or find, under a very long path | The folder path is too long | Ask Jeff to move the folder to a shorter path, delete `.venv` and run `uv sync` again |

Produced on the clean copy while this document was tested:

| What you see | What it means | What to do |
|---|---|---|
| `UnicodeDecodeError` raised from `dotenv` | `.env` was written as UTF-16 | Delete `.env` and create it again as Part 2 shows |
| `FredError: FRED request failed for ...` with `URLError` | FRED cannot be reached from this network | Ask Jeff. Do not invent proxy settings |
| `MissingInputError: no Bloomberg data for ...` | That input has not been pulled yet | `copilot-implement.md`, Phases 1 and 2 |
| `Yahoo Finance is switched off` | Something tried to pull from Yahoo while the source is Bloomberg | It was stopped. Show Jeff what called it; do not work around it |
| `NO READING: ...` | The pull cannot support an honest reading; nothing was recorded | Show Jeff the line |
| `SnapshotError: snapshot file missing` | A script or test asked for the frozen snapshot, which is at home | Do not run `research\p9_six_month.py` or `scripts\freeze_snapshot.py` here |
| A test fails | A control did not hold on this machine | Stop. Never edit a pin, a test or a record to make it pass |
