"""Synthetic secured-financing book with real Treasury funding proxies. USD units."""
from pathlib import Path
import hashlib
import json
import os
import tempfile
from datetime import date
import numpy as np
import pandas as pd
os.environ.setdefault('MPLCONFIGDIR', str(Path(tempfile.gettempdir())/'repo_model_mpl'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent

def funding(market_value, haircut):
    return np.asarray(market_value) * (1 - np.asarray(haircut))

def margin_cash(principal, stressed_value, stressed_haircut):
    """Cash paydown restoring haircut; alternative to posting additional collateral."""
    return np.maximum(np.asarray(principal) - funding(stressed_value, stressed_haircut), 0)

def build_book():
    # All positions, prices, haircuts, spreads, permissions and stresses are hypothetical.
    rows = []
    assumptions = [
        ('Treasury', 60e6, .02, 12, .03, .01, .80),
        ('Agency MBS', 40e6, .05, 30, .08, .03, .60),
        ('IG corporate', 30e6, .08, 55, .12, .05, .40),
        ('Equity', 20e6, .15, 90, .25, .10, .25),
    ]
    for i, (asset, value, haircut, spread, shock, addon, eligible) in enumerate(assumptions):
        for term, weight, days in [('overnight', .6, 1), ('term', .4, 30)]:
            rows.append(dict(trade_id=f'R{i}_{term}', collateral=asset, term=term, days=days,
                             market_value=value*weight, haircut=haircut,
                             spread_bps=spread+(15 if term=='term' else 0),
                             price_loss=shock, haircut_addon=addon,
                             reverse_market_value=value*weight*.5, reuse_permission=eligible))
    return pd.DataFrame(rows)

def calculate(book, proxy):
    b = book.copy()
    b['repo_cash'] = funding(b.market_value, b.haircut)
    b['proxy_pct'] = proxy['1 Mo']
    b['repo_rate'] = b.proxy_pct/100 + b.spread_bps/10000
    b['annual_repo_cost'] = b.repo_cash*b.repo_rate
    b['contract_interest'] = b.annual_repo_cost*b.days/360
    # Reverse repo lends cash at a hypothetical 10 bp below the proxy.
    b['reverse_cash_lent'] = funding(b.reverse_market_value, b.haircut)
    b['reverse_rate'] = b.proxy_pct/100 - .001
    b['annual_reverse_income'] = b.reverse_cash_lent*b.reverse_rate
    b['reused_value'] = b.reverse_market_value*b.reuse_permission
    # External lenders demand two extra haircut points on received collateral.
    b['reuse_haircut'] = b.haircut+.02
    b['reuse_cash'] = funding(b.reused_value, b.reuse_haircut)
    b['annual_reuse_cost'] = b.reuse_cash*(b.repo_rate+.001)
    b['annual_net_cost'] = b.annual_repo_cost+b.annual_reuse_cost-b.annual_reverse_income
    b['net_cash_raised'] = b.repo_cash+b.reuse_cash-b.reverse_cash_lent
    return b

def stress(b, name, severity, funding_bps, rollover_failure, recall):
    s = b[['trade_id', 'collateral', 'term']].copy()
    loss = b.price_loss*severity
    h = np.minimum(b.haircut+b.haircut_addon*severity, .99)
    rh = np.minimum(b.reuse_haircut+b.haircut_addon*severity, .99)
    s['owned_margin_paydown'] = margin_cash(b.repo_cash, b.market_value*(1-loss), h)
    s['reuse_margin_paydown'] = margin_cash(b.reuse_cash, b.reused_value*(1-loss), rh)
    # No reverse-repo margin inflow credited: conservative gross liquidity view.
    remaining = b.repo_cash-s.owned_margin_paydown+b.reuse_cash-s.reuse_margin_paydown
    s['overnight_rollover_gap'] = np.where(b.term.eq('overnight'), remaining*rollover_failure, 0)
    # Recall is a separate scenario so it cannot double-count margin or rollover.
    s['recall_cash_gap'] = b.reuse_cash*recall
    s['gross_cash_need'] = s.owned_margin_paydown+s.reuse_margin_paydown+s.overnight_rollover_gap+s.recall_cash_gap
    # A one-year run rate after overnight repricing, before balance adjustments.
    s['incremental_annual_cost'] = np.where(b.term.eq('overnight'), (b.repo_cash+b.reuse_cash)*funding_bps/10000, 0)
    s.insert(0, 'scenario', name)
    return s

def main():
    out = ROOT/'outputs'; out.mkdir(exist_ok=True)
    frames, sources = [], []
    for path in sorted((ROOT/'data').glob('treasury_*.csv')):
        f = pd.read_csv(path); f['Date'] = pd.to_datetime(f.Date)
        frames.append(f)
        year = path.stem.split('_')[1]
        sources.append(dict(file=str(path.relative_to(ROOT)), label='real: user-provided Treasury par yields',
            source_url=f'https://home.treasury.gov/resource-center-data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve&field_tdr_date_value={year}',
            download_date='Unknown: supplied on disk; no download performed',
            inspected_date=str(date.today()), sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    rates = pd.concat(frames).sort_values('Date').reset_index(drop=True)
    assert not rates.Date.duplicated().any(), 'Duplicate rate dates'
    rates['1 Mo'] = pd.to_numeric(rates['1 Mo'], errors='coerce')
    rates = rates.dropna(subset=['1 Mo'])
    assert len(rates) and rates.Date.max() <= pd.Timestamp(date.today())
    latest = rates.iloc[-1]
    b = calculate(build_book(), latest)
    scenarios = [('unchanged',0,0,0,0), ('price_only',1,0,0,0),
                 ('price_and_haircut',1,0,0,0), ('combined_liquidity',1,150,.25,0),
                 ('full_reuse_recall',0,0,0,1)]
    parts = []
    for name, sev, shift, roll, recall in scenarios:
        source = b.copy()
        if name=='price_only': source['haircut_addon'] = 0
        parts.append(stress(source,name,sev,shift,roll,recall))
    detail = pd.concat(parts, ignore_index=True)
    totals = detail.groupby('scenario',sort=False).sum(numeric_only=True)
    history = rates[['Date','1 Mo']].copy()
    history['annual_net_cost_constant_book'] = [calculate(build_book(), row).annual_net_cost.sum() for _,row in rates.iterrows()]
    b.to_csv(out/'synthetic_book.csv', index=False)
    detail.to_csv(out/'stress_by_trade.csv', index=False)
    totals.to_csv(out/'stress_summary.csv')
    history.to_csv(out/'historical_proxy_cost.csv', index=False)
    (out/'data_sources.json').write_text(json.dumps(sources,indent=2)+'\n')
    m = dict(rate_date=str(latest.Date.date()), treasury_one_month_proxy_pct=float(latest['1 Mo']),
        real_observations=len(rates), owned_collateral_usd=float(b.market_value.sum()),
        repo_cash_usd=float(b.repo_cash.sum()), reverse_cash_lent_usd=float(b.reverse_cash_lent.sum()),
        reused_collateral_usd=float(b.reused_value.sum()), reuse_cash_usd=float(b.reuse_cash.sum()),
        net_cash_raised_usd=float(b.net_cash_raised.sum()), annual_net_cost_usd=float(b.annual_net_cost.sum()),
        contract_repo_interest_usd=float(b.contract_interest.sum()),
        weighted_repo_rate_pct=float(np.average(b.repo_rate,weights=b.repo_cash)*100),
        price_only_cash_need_usd=float(totals.loc['price_only','gross_cash_need']),
        price_haircut_cash_need_usd=float(totals.loc['price_and_haircut','gross_cash_need']),
        combined_cash_need_usd=float(totals.loc['combined_liquidity','gross_cash_need']),
        overnight_incremental_annual_cost_usd=float(totals.loc['combined_liquidity','incremental_annual_cost']),
        full_recall_cash_gap_usd=float(totals.loc['full_reuse_recall','gross_cash_need']))
    (out/'metrics.json').write_text(json.dumps(m,indent=2)+'\n')
    fig, ax = plt.subplots(1,2,figsize=(12,4))
    ax[0].plot(history.Date,history['1 Mo']); ax[0].set(title='Real Treasury one-month par yield: funding proxy',ylabel='Percent')
    totals.gross_cash_need.div(1e6).plot.bar(ax=ax[1],rot=25)
    ax[1].set(title='Synthetic gross liquidity needs',ylabel='USD millions',xlabel='Scenario')
    fig.tight_layout(); fig.savefig(out/'funding_and_stress.png',dpi=160); plt.close(fig)
    metrics_text = '\n'.join(f'- {k}: {v}' for k,v in m.items())
    notes = f'''# Repo and Securities Financing: Haircut, Funding Cost and Collateral Reuse Model

## What it is
A hypothetical secured-financing book using real local Treasury par yields as a funding-rate proxy. The Treasury proxy is not SOFR, an overnight fixing, or an executable repo quote. No market repo observations or actual positions are claimed.

## Tech / skills
Python with numpy, pandas and matplotlib. Secured funding arithmetic, haircut stress, maturity segmentation, collateral inventory permissions, liquidity accounting, data provenance and reproducible scenario analysis. No packages added.

## Scope / role
Solo implementation of a deterministic borrower-side financing model with owned collateral, reverse repo cash lending and permitted onward repo of received collateral. Overnight and term financing use the same one-month proxy with explicit synthetic term spreads. Interest uses ACT/360. Contract interest is for owned-collateral repos only; annual net cost includes reuse borrowing costs less reverse repo income. Annual figures are run rates, not realized profit or contractual lifetime totals.

## Results (printed by the executed code)
{metrics_text}

## Data and assumptions
Raw real Treasury files remain unchanged in data/. Each source URL, SHA digest, inspection date and download-date availability is recorded in outputs/data_sources.json. These are source attribution URLs, not evidence of a download in this session. Original download dates are unknown. All book positions, permissions, spreads, haircuts, price shocks, haircut increases, rollover assumptions and recall scenarios are synthetic. Detailed assumptions are saved in outputs/synthetic_book.csv.

Cash principal equals collateral value times one minus haircut. Margin is the positive cash paydown needed after price and haircut changes; posting extra securities is an alternative not modeled. Haircut changes assume contractual remargin rights, including for term trades. Combined stress adds a partial overnight rollover failure on the balance remaining after margin paydown. Reverse repo margin receipts and cash buffers are excluded, so the output is a gross funding requirement, not a net shortfall. Full reuse recall is a standalone immediate unwind of onward repos without incoming reverse repo repayment. No collateral is reused recursively. The historical cost series holds this synthetic book fixed and varies only the real proxy; it is not a trading backtest.

## Limitations
No default probability, liquidation execution, accrued-interest margin, settlement lag, netting, taxes, capital, regulatory ratios, securities lending fee economics or legal enforceability analysis. Reuse permissions are illustrative. Parallel price shocks are chosen assumptions, not estimated distributions. Overnight repricing costs hold balances fixed; term costs remain fixed until maturity. No claim of SOFR calibration or forecast accuracy.

## Status / verification
Built and locally verified. Run date: {date.today()}. Reproduce from this directory: `python3 repo_model.py` followed by `python3 -m unittest -v`.
'''
    (ROOT/'Project_Notes.md').write_text(notes)
    print(notes)

if __name__ == '__main__':
    main()
