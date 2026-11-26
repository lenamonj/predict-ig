# Six-month IG score: data register

One row per data series the score uses: what it is, where it comes from, what the model does with it and where it is stored. A test (`tests/test_data_register.py`) fails if this table and the model's inputs ever differ.

## Series

| Series | What it is | Provider and route | Used for | Stored |
|---|---|---|---|---|
| `DBAA` | Moody's seasoned Baa corporate bond yield, daily | Moody's, through FRED | The long Baa spread (Baa yield less the 30-year Treasury): valuation factor A1 and momentum factors I1, I2, I3. Baa less Aaa: factors C1, C2 | Cache and frozen snapshot |
| `DAAA` | Moody's seasoned Aaa corporate bond yield, daily | Moody's, through FRED | Baa less Aaa: factors C1, C2 | Cache and frozen snapshot |
| `DGS30` | 30-year Treasury constant maturity yield | Federal Reserve Board H.15, through FRED | The long Baa spread: factors A1, I1, I2, I3 | Cache and frozen snapshot |
| `DGS20` | 20-year Treasury constant maturity yield | Federal Reserve Board H.15, through FRED | Stands in for the 30-year yield only if that series has no value | Cache and frozen snapshot |
| `DGS10` | 10-year Treasury constant maturity yield | Federal Reserve Board H.15, through FRED | 10-year yield change: factor E1. Realized rate volatility before 2002-11: factor B5 | Cache and frozen snapshot |
| `DGS2` | 2-year Treasury constant maturity yield | Federal Reserve Board H.15, through FRED | Policy path priced in (2-year yield less the policy rate): factor E6 | Cache and frozen snapshot |
| `DFII10` | 10-year inflation-indexed Treasury yield | Federal Reserve Board H.15, through FRED | Real yield change: factor E3 | Cache and frozen snapshot |
| `T10Y2Y` | 10-year less 2-year Treasury yield | Federal Reserve Bank of St. Louis, through FRED | Curve slope: factor E2 | Cache and frozen snapshot |
| `T10YIE` | 10-year breakeven inflation rate | Federal Reserve Bank of St. Louis, through FRED | Breakeven change: factor E4 | Cache and frozen snapshot |
| `EFFR` | Effective federal funds rate | Federal Reserve Bank of New York, through FRED | Policy rate in factor E6 | Cache and frozen snapshot |
| `DFF` | Federal funds effective rate, H.15 | Federal Reserve Board H.15, through FRED | Policy rate in factor E6 before `EFFR` begins | Cache and frozen snapshot |
| `VIXCLS` | Cboe Volatility Index (VIX) | Cboe, through FRED | VIX level, change and term structure: factors B1, B2, B3 | Cache and frozen snapshot |
| `VXVCLS` | Cboe 3-month volatility index | Cboe, through FRED | VIX term structure: factor B3 | Cache and frozen snapshot |
| `^GSPC` | S&P 500 index | Yahoo Finance, through the yfinance library | 3-month return and drawdown: factors D1, D2. Base for the relative factors D3, D4 | Cache and frozen snapshot |
| `^BKX` | KBW Bank index | Yahoo Finance, through the yfinance library | Banks against the S&P 500: factor D3 | Cache and frozen snapshot |
| `^RUT` | Russell 2000 index | Yahoo Finance, through the yfinance library | Small caps against the S&P 500: factor D4 | Cache and frozen snapshot |
| `^MOVE` | ICE BofA MOVE index of Treasury volatility | Yahoo Finance, through the yfinance library | MOVE level and change: factors B4, B5 | Cache and frozen snapshot |
| `BAMLC0A0CM` | ICE BofA US Corporate Index option-adjusted spread | ICE Data Indices, through FRED | Not a model input. It measures the money a score makes and feeds the index-only cross-check | Target store |

Where things are stored, all on the home machine and none of it in git:

- Cache: `data/cache/`, refreshed by each pull.
- Frozen snapshot: `data/snapshots/2026-11-08/`, with a second copy outside the repo. Its file hashes are in `config/snapshot_manifest.json`.
- Target store: `data/target/`, append-only.

The model reads no macroeconomic release, no survey and no revised or re-estimated series.
