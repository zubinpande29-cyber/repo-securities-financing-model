# Repo and Securities Financing Model

**Data:** a hypothetical repo book ($150 million collateral). The real US Treasury 1-month par yield (4.31% on 2026-12-18) is used as a funding-rate proxy. It is not SOFR.

## Results (from `outputs/metrics.json`)

| Metric | USD |
|---|---:|
| Net cash raised | 112,375,000 |
| Annual net financing cost | 5,664,445.50 |
| Price-and-haircut stress cash requirement | 20,638,250 |
| Combined margin and rollover requirement | 45,003,762.50 |
| Standalone full reuse recall requirement | 41,675,000 |

![Funding and stress](outputs/funding_and_stress.png)

A hypothetical repo and reverse repo book with collateral haircuts, overnight versus term costs, cash margin stress, rollover risk and permitted collateral reuse. Real local Treasury one-month par yields supply a funding proxy. This is not SOFR. All positions and financing terms are synthetic.

Run from this directory with the existing Python environment:

```sh
python3 repo_model.py > outputs/run_log.txt
python3 -m unittest -v
```

Requires numpy, pandas and matplotlib; no additional installation. Raw user-provided Treasury CSVs in `data/` are read without network access or modification. Their original download dates are unknown. `outputs/data_sources.json` records attribution URLs and file hashes.

Review `Project_Notes.md` for generated results and assumptions, `outputs/metrics.json` for headline figures, `outputs/synthetic_book.csv` for all book assumptions and funding calculations, and `outputs/stress_summary.csv` for scenario totals. `outputs/stress_by_trade.csv` supplies trade detail; `outputs/historical_proxy_cost.csv` holds a constant-book proxy sensitivity series. `outputs/funding_and_stress.png` plots the real proxy and hypothetical liquidity requirements.

Model conventions: cash = market value times (one minus haircut). Margin stress uses cash paydown to restore the required haircut. The combined liquidity scenario adds failed overnight rollover after margin paydown. Standalone reuse recall requires repayment of onward borrowing without concurrent return of reverse repo cash. Reverse repo margin inflows are excluded from the gross liquidity requirement. Annual net cost subtracts reverse repo interest income from owned and reused collateral borrowing costs. These are illustrative accounting and liquidity scenarios, not forecasts, actual desk exposures or regulatory capital calculations.
