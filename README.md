# Treasury Repo Stress & Hedge Fund Positioning Monitor

A framework for monitoring the conditions that govern the U.S. Treasury basis trade — net carry, hedge fund positioning, rate volatility, and funding stress — and classifying daily market regimes from 2020 through 2024.

## Background

The Treasury basis trade is a hedge fund strategy that pairs long cash Treasury positions with short Treasury futures, financed via repo and levered ~50-100x. As of late 2024, leveraged funds held roughly $1 trillion of net short Treasury futures notional, with the largest single concentration in the 10Y Note contract. The trade has become large enough that its potential disorderly unwind is monitored by the Federal Reserve, the Office of Financial Research, and the BIS.

This project builds a daily monitor for the four conditions that determine when the basis trade is profitable, when it is risky, and when the Treasury market is dislocated — using only public free data.

## Methodology

### Data sources
- **10Y Treasury yield** — FRED (DGS10)
- **10Y Treasury futures (ZN)** — yfinance
- **SOFR** — FRED (SOFR)
- **IORB / IOER** — FRED (IORB, IOER)
- **CFTC Leveraged Funds positioning** — CFTC Traders in Financial Futures weekly report

### Derived indicators
- **Net carry**: 3-month coupon income minus SOFR financing cost on a synthetic on-the-run 10Y par bond
- **Positioning extremity**: 60-day rolling z-score of CFTC Leveraged Funds net position in 10Y futures
- **Rate volatility**: 21-day rolling standard deviation of daily yield changes, evaluated against in-sample 85th and 95th percentiles
- **Funding stress**: SOFR minus IORB spread; sustained positive readings indicate dealer balance-sheet pressure or collateral scarcity

### Regime classification

Each trading day is classified into one of four regimes:

| Regime | Definition |
|---|---|
| `CALM_CARRY` | Positive carry, normal positioning, low rate vol |
| `CROWDED_CARRY` | Positive carry but extreme leveraged-funds short positioning |
| `NEGATIVE_CARRY` | Financing cost exceeds coupon income |
| `STRESS` | Any of: extreme rate vol (95th pct); high vol with funding stress; extreme positioning with vol shock; funding stress with negative carry |

The STRESS criteria are deliberately disjunctive so that an event triggering on any single dimension is captured. This is what allows the framework to classify March 2020 (vol-driven, before basis trade buildup) and March 2023 (positioning-driven, with funding stress) consistently despite their very different signatures.

### Scope and limitations

This framework monitors the **conditions governing** the basis trade, not the basis itself. A direct measurement of cash-futures basis would require CUSIP-level secondary market Treasury bond prices, which are not available without Bloomberg, Refinitiv, or WRDS access. The cost-of-carry framework and positioning indicators capture the dynamics of basis trade profitability and stress without measuring the spread directly.

Conversion factor mechanics and CTD (cheapest-to-deliver) identification are out of scope for the same reason. Calibration is in-sample on the full 2020-2024 distribution; this is appropriate for a descriptive framework but would need out-of-sample validation for any forward-looking application.

## Results

### Regime distribution (Jan 2020 – Dec 2024, 1,249 trading days)

| Regime | Days | % of sample |
|---|---|---|
| CALM_CARRY | 581 | 46.5% |
| NEGATIVE_CARRY | 487 | 39.0% |
| STRESS | 115 | 9.2% |
| CROWDED_CARRY | 56 | 4.5% |
| WARMUP | 10 | 0.8% |

### Validation: stress events captured

| Event | Window | Stress days | Peak rate vol | Peak SOFR-IORB |
|---|---|---|---|---|
| March 2020 dash-for-cash | Mar 1 – Apr 15 2020 | 24 / 32 | 0.143 | +44 bps |
| March 2023 SVB collapse | Mar 1 – Apr 1 2023 | 8 / 23 | 0.106 | -3 bps |

The framework correctly classifies the two most material U.S. Treasury stress events of the post-pandemic era. The contrast between them is itself informative: 2020 was a funding-market dislocation (SOFR-IORB spiked to +44 bps); 2023 was a flight-to-quality with no funding stress (SOFR-IORB stayed flat near -3 bps), reflecting the success of the BTFP facility in preventing a 2020-style cash dash.

### Case studies

**Case 1 — March 2020 dash-for-cash and Fed intervention.** Rate vol tripled in three weeks; SOFR-IORB blew out to +44 bps; Fed announced unlimited QE on March 23, after which SOFR-IORB inverted persistently as reserves flooded the system. The basis trade had not yet built up materially, so positioning data is sparse for this event — the story is vol and funding stress.

**Case 2 — March 2023 SVB collapse.** Yields fell sharply on flight-to-quality (4.0% → 3.4%); rate vol elevated to ~0.10 but not to 2020 levels; funding markets held up under the BTFP backstop. Notably, hedge funds extended basis trade shorts during the crisis (-800K → -1.4M contracts), indicating positioning resilience even through bank failures.

**Case 3 — The 2022-2024 buildup.** Leveraged funds net short positions in 10Y futures grew from +500K to roughly -2,000K contracts over three years, representing the buildup the Fed and OFR have flagged as a systemic concern. Critically, positioning continued to grow even as net carry turned negative in 2023 — hedge funds were paying to hold the trade, betting on convergence at expiry, which increases unwind risk if forced out.

## Repository structure

    treasury_basis/
    ├── 01_data_check.py              # Initial data plumbing test
    ├── 02_full_data_pull.py          # Pulls all four data sources, joins panel
    ├── 03_basis_calculator.py        # Cost-of-carry, net carry computation
    ├── 04_stress_regimes.py          # Regime classification framework
    ├── 05_case_studies.py            # March 2020, March 2023, 2022-24 buildup
    ├── 03_basis_panel.png            # Carry and futures vs cash visualization
    ├── 04_stress_regimes.png         # Full-sample regime classification
    ├── 05_case1_march2020.png        # March 2020 dash-for-cash
    ├── 05_case2_svb.png              # March 2023 SVB stress
    ├── 05_case3_buildup.png          # 2022-2024 positioning buildup
    └── README.md

Reproducibility: scripts are numbered in execution order. Each writes its output to disk and the next reads from it. A free FRED API key (in `.env`) is required.

## Visualizations

- [Stress regimes (full sample)](04_stress_regimes.png)
- [March 2020 case study](05_case1_march2020.png)
- [March 2023 SVB case study](05_case2_svb.png)
- [2022-2024 basis trade buildup](05_case3_buildup.png)

## References

- BIS Quarterly Review, "The Treasury market in spring 2020" (2020)
- Barth & Kahn, "Hedge Funds and the Treasury Cash-Futures Disconnect" (OFR Working Paper, 2021)
- Federal Reserve OFR working papers on Treasury basis trade positioning (2023-2024)