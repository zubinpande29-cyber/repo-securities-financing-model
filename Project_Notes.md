# Repo and Securities Financing: Haircut, Funding Cost and Collateral Reuse Model

## What it is
A hypothetical secured-financing book using real local Treasury par yields as a funding-rate proxy. The Treasury proxy is not SOFR, an overnight fixing, or an executable repo quote. No market repo observations or actual positions are claimed.

## Tech / skills
Python with numpy, pandas and matplotlib. Secured funding arithmetic, haircut stress, maturity segmentation, collateral inventory permissions, liquidity accounting, data provenance and reproducible scenario analysis. No packages added.

## Scope / role
Solo implementation of a deterministic borrower-side financing model with owned collateral, reverse repo cash lending and permitted onward repo of received collateral. Overnight and term financing use the same one-month proxy with explicit synthetic term spreads. Interest uses ACT/360. Contract interest is for owned-collateral repos only; annual net cost includes reuse borrowing costs less reverse repo income. Annual figures are run rates, not realized profit or contractual lifetime totals.

## Results (printed by the executed code)
- rate_date: 2026-12-18
- treasury_one_month_proxy_pct: 4.31
- real_observations: 1742
- owned_collateral_usd: 150000000.0
- repo_cash_usd: 141400000.0
- reverse_cash_lent_usd: 70700000.0
- reused_collateral_usd: 44500000.0
- reuse_cash_usd: 41675000.0
- net_cash_raised_usd: 112375000.0
- annual_net_cost_usd: 5664445.5
- contract_repo_interest_usd: 237499.5
- weighted_repo_rate_pct: 4.716082036775106
- price_only_cash_need_usd: 15116750.0
- price_haircut_cash_need_usd: 20638250.0
- combined_cash_need_usd: 45003762.5
- overnight_incremental_annual_cost_usd: 1647675.0
- full_recall_cash_gap_usd: 41675000.0

## Data and assumptions
Raw real Treasury files remain unchanged in data/. Each source URL, SHA digest, inspection date and download-date availability is recorded in outputs/data_sources.json. These are source attribution URLs, not evidence of a download in this session. Original download dates are unknown. All book positions, permissions, spreads, haircuts, price shocks, haircut increases, rollover assumptions and recall scenarios are synthetic. Detailed assumptions are saved in outputs/synthetic_book.csv.

Cash principal equals collateral value times one minus haircut. Margin is the positive cash paydown needed after price and haircut changes; posting extra securities is an alternative not modeled. Haircut changes assume contractual remargin rights, including for term trades. Combined stress adds a partial overnight rollover failure on the balance remaining after margin paydown. Reverse repo margin receipts and cash buffers are excluded, so the output is a gross funding requirement, not a net shortfall. Full reuse recall is a standalone immediate unwind of onward repos without incoming reverse repo repayment. No collateral is reused recursively. The historical cost series holds this synthetic book fixed and varies only the real proxy; it is not a trading backtest.

## Limitations
No default probability, liquidation execution, accrued-interest margin, settlement lag, netting, taxes, capital, regulatory ratios, securities lending fee economics or legal enforceability analysis. Reuse permissions are illustrative. Parallel price shocks are chosen assumptions, not estimated distributions. Overnight repricing costs hold balances fixed; term costs remain fixed until maturity. No claim of SOFR calibration or forecast accuracy.

## Status / verification
Built and locally verified. Run date: 2026-12-20. Reproduce from this directory: `python3 repo_model.py` followed by `python3 -m unittest -v`.
