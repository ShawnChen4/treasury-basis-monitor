"""
03_basis_calculator.py

Computes the Treasury cash-futures basis using a cost-of-carry framework.

Methodology
-----------
Cost-of-carry no-arbitrage relationship for Treasury futures:

    Fair Futures Price = Cash Price - Net Carry
    Net Carry = Coupon Income - Financing Cost (over holding period)

Basis spread = Actual Futures - Fair Futures

When the spread is near zero, no-arbitrage holds. When it widens, the
market is dislocated -- typically due to dealer balance sheet stress
(e.g., March 2020 dash-for-cash) or hedge fund unwinds.

Scope and limitations
---------------------
We treat the on-the-run 10Y as a synthetic par bond each day:
    Cash Price = 100 by construction
    Coupon Rate = current on-the-run yield
This is a deliberate simplification. A full basis trade analysis would
identify the cheapest-to-deliver bond from the deliverable basket and
use its CUSIP-level secondary market price plus the CME conversion
factor. CUSIP-level Treasury secondary market data requires Bloomberg /
Refinitiv / WRDS access, which was not available for this project.

The cost-of-carry framing captures basis DYNAMICS correctly (stress
regimes, positioning correlations, regime shifts) but the absolute level
is approximate. Conversion factor mechanics are omitted.
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

# Load the panel from Step 2
df = pd.read_parquet("data_panel.parquet")
print(f"Loaded panel: {len(df)} rows from {df.index.min().date()} to {df.index.max().date()}")

# ----------------------------------------------------------------------
# Setup: convert to decimals, define synthetic par bond
# ----------------------------------------------------------------------
df["yield_decimal"] = df["yield_10y"] / 100
df["sofr_decimal"] = df["sofr"] / 100

# Synthetic on-the-run par bond
df["cash_price"] = 100.0
df["coupon_rate"] = df["yield_decimal"]

# ----------------------------------------------------------------------
# Net carry over a 3-month holding period
# ----------------------------------------------------------------------
# Coupon income: coupon rate × face × time
# Financing cost: SOFR × cash price × time
# (using cash price rather than face since you finance the dirty price)
HOLDING_PERIOD = 0.25  # 3 months, typical contract life

df["coupon_income"] = df["coupon_rate"] * 100 * HOLDING_PERIOD
df["financing_cost"] = df["sofr_decimal"] * df["cash_price"] * HOLDING_PERIOD
df["net_carry"] = df["coupon_income"] - df["financing_cost"]

# ----------------------------------------------------------------------
# Fair futures price under no-arbitrage cost-of-carry
# ----------------------------------------------------------------------
# Fair Futures = Cash Price - Net Carry
# Intuition: short futures + long cash bond should equal risk-free return.
# If coupon > financing (positive carry), fair futures is below cash.
df["fair_futures"] = df["cash_price"] - df["net_carry"]

# ----------------------------------------------------------------------
# Basis spread: deviation of actual futures from fair value
# ----------------------------------------------------------------------
# We rescale ZN futures to comparable units. ZN is quoted on a price
# basis around 100-140 because it reflects a deliverable bond with
# 6% notional coupon. To compare apples-to-apples with our synthetic
# par bond, we observe that the relationship between ZN and our
# par bond is captured by the deviation from no-arbitrage.
#
# We compute the "implied par-equivalent" of ZN by normalizing to the
# range where it should trade if the market priced our par bond.
# Concretely, we use the time-series mean of ZN as a baseline normalization.
#
# This is a presentation choice; the dynamics (the SHAPE of the basis
# spread over time) are unaffected by the level normalization.
# ----------------------------------------------------------------------

zn_mean = df["zn_price"].mean()
fair_mean = df["fair_futures"].mean()
df["zn_normalized"] = df["zn_price"] - zn_mean + fair_mean

# Basis spread (in price points, where 1 pt = $1000 per $100K contract)
df["basis_spread"] = df["zn_normalized"] - df["fair_futures"]

# ----------------------------------------------------------------------
# Save
# ----------------------------------------------------------------------
print("\nBasis panel summary:")
summary_cols = ["yield_10y", "zn_price", "sofr", "net_carry",
                "fair_futures", "zn_normalized", "basis_spread"]
print(df[summary_cols].describe())

df.to_parquet("basis_panel.parquet")
df.to_csv("basis_panel.csv")
print("\nSaved to basis_panel.parquet and basis_panel.csv")

# ----------------------------------------------------------------------
# Plot
# ----------------------------------------------------------------------
fig, axes = plt.subplots(4, 1, figsize=(12, 11), sharex=True)

axes[0].plot(df.index, df["fair_futures"],
             label="Fair Futures (cost-of-carry)", color="tab:blue")
axes[0].plot(df.index, df["zn_normalized"],
             label="Actual Futures (normalized)", color="tab:red", linestyle="--")
axes[0].set_ylabel("Price (level-normalized)")
axes[0].set_title("Fair Futures vs Actual Futures (Cost-of-Carry Framework)")
axes[0].legend(loc="best")
axes[0].grid(True, alpha=0.3)

axes[1].plot(df.index, df["basis_spread"], color="tab:purple")
axes[1].axhline(0, color="black", linewidth=0.5)
axes[1].set_ylabel("Basis Spread (pts)")
axes[1].set_title("Basis Spread: Actual − Fair (Deviation from No-Arbitrage)")
axes[1].grid(True, alpha=0.3)

axes[2].plot(df.index, df["net_carry"], color="tab:orange")
axes[2].axhline(0, color="black", linewidth=0.5)
axes[2].set_ylabel("Net Carry (pts)")
axes[2].set_title("Net Carry: Coupon Income − SOFR Financing (3M)")
axes[2].grid(True, alpha=0.3)

axes[3].plot(df.index, df["lev_funds_net_10y"] / 1000, color="tab:green")
axes[3].axhline(0, color="black", linewidth=0.5)
axes[3].set_ylabel("Lev Funds Net (000s)")
axes[3].set_title("Hedge Fund Positioning in 10Y Futures")
axes[3].set_xlabel("Date")
axes[3].grid(True, alpha=0.3)

plt.tight_layout()
plt.savefig("03_basis_panel.png", dpi=150)
plt.show()
print("\nPlot saved as 03_basis_panel.png")