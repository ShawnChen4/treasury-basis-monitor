"""
04_stress_regimes.py

Classifies daily Treasury market conditions into regimes using:
  - Net carry (positive vs negative)
  - Hedge fund positioning extremity (60D z-score)
  - Rate volatility (21D stdev of yield changes, percentile-based)
  - Funding stress (SOFR vs IORB spread)

Regimes:
  CALM_CARRY     - positive carry, normal positioning, low vol
  CROWDED_CARRY  - positive carry, extreme short positioning
  NEGATIVE_CARRY - financing cost exceeds coupon income
  STRESS         - high rate vol OR funding dislocation OR extreme positioning + vol shock

Stress definition revised to capture March 2020 (rate vol shock without
prior positioning buildup) and 2022-23 events (positioning extremes with
funding stress).
"""

import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from fredapi import Fred
from dotenv import load_dotenv

load_dotenv()
FRED_API_KEY = os.getenv("FRED_API_KEY")
fred = Fred(api_key=FRED_API_KEY)

df = pd.read_parquet("basis_panel.parquet")
print(f"Loaded panel: {len(df)} rows")

# ----------------------------------------------------------------------
# Pull IORB (Interest on Reserve Balances) from FRED for funding stress
# ----------------------------------------------------------------------
print("Pulling IORB from FRED...")
# IORB started Jul 2021; before that, IOER is the equivalent
iorb = fred.get_series("IORB", observation_start="2021-07-29",
                       observation_end="2025-01-01")
ioer = fred.get_series("IOER", observation_start="2020-01-01",
                       observation_end="2021-07-28")
combined_iorb = pd.concat([ioer, iorb])
combined_iorb.name = "iorb"
df = df.join(combined_iorb)
df["iorb"] = df["iorb"].ffill()
print(f"  IORB joined. Coverage: {df['iorb'].notna().sum()} of {len(df)} rows.")

# ----------------------------------------------------------------------
# Compute regime indicators (with shorter windows so March 2020 classifies)
# ----------------------------------------------------------------------

# 1. Rate volatility: 21-day rolling stdev of yield changes
df["yield_chg"] = df["yield_10y"].diff()
df["rate_vol"] = df["yield_chg"].rolling(21, min_periods=10).std()

# 2. Positioning extremity: 60-day rolling z-score (was 252)
#    Short window = quicker to start classifying. Trade-off is less stable
#    baseline, but defensible for stress detection.
pos_window = 60
df["pos_mean"] = df["lev_funds_net_10y"].rolling(pos_window, min_periods=10).mean()
df["pos_std"] = df["lev_funds_net_10y"].rolling(pos_window, min_periods=10).std()
df["pos_zscore"] = (df["lev_funds_net_10y"] - df["pos_mean"]) / df["pos_std"]

# 3. Funding stress: SOFR - IORB spread
#    SOFR should trade close to IORB in normal times; spikes above IORB
#    indicate funding pressure (collateral hoarding, dealer balance sheet stress).
df["sofr_iorb_spread"] = df["sofr"] - df["iorb"]

# ----------------------------------------------------------------------
# Regime thresholds
# ----------------------------------------------------------------------
VOL_HIGH = df["rate_vol"].quantile(0.85)
VOL_EXTREME = df["rate_vol"].quantile(0.95)  # for standalone stress trigger
POS_EXTREME = -1.5
CARRY_NEGATIVE = 0
FUNDING_STRESS = 0.05  # SOFR more than 5 bps above IORB is meaningful

print(f"\nRegime thresholds:")
print(f"  Rate vol high (85th pct): {VOL_HIGH:.4f}")
print(f"  Rate vol EXTREME (95th pct): {VOL_EXTREME:.4f}")
print(f"  Positioning extreme: z-score < {POS_EXTREME}")
print(f"  Carry negative: net_carry < {CARRY_NEGATIVE}")
print(f"  Funding stress: SOFR-IORB > {FUNDING_STRESS}")

# ----------------------------------------------------------------------
# Classify each day
# ----------------------------------------------------------------------
# Stress hierarchy (most severe first):
#   STRESS:
#     - extreme rate vol alone (95th pct) - captures March 2020
#     - high rate vol + funding stress
#     - extreme positioning + high rate vol
#   NEGATIVE_CARRY:
#     - net_carry < 0 and not STRESS
#   CROWDED_CARRY:
#     - extreme positioning, positive carry, no vol shock
#   CALM_CARRY:
#     - everything else

def classify(row):
    # Only WARMUP if we have NO indicators at all
    if pd.isna(row["rate_vol"]) and pd.isna(row["pos_zscore"]):
        return "WARMUP"

    # Indicators (treat NaN as "not triggered" rather than blocking)
    vol_high = pd.notna(row["rate_vol"]) and row["rate_vol"] > VOL_HIGH
    vol_extreme = pd.notna(row["rate_vol"]) and row["rate_vol"] > VOL_EXTREME
    pos_extreme = pd.notna(row["pos_zscore"]) and row["pos_zscore"] < POS_EXTREME
    carry_neg = pd.notna(row["net_carry"]) and row["net_carry"] < CARRY_NEGATIVE
    funding_stressed = (pd.notna(row["sofr_iorb_spread"]) and
                        row["sofr_iorb_spread"] > FUNDING_STRESS)

    # STRESS: any of these conditions trigger it
    if vol_extreme:
        return "STRESS"
    if vol_high and funding_stressed:
        return "STRESS"
    if pos_extreme and vol_high:
        return "STRESS"
    if funding_stressed and carry_neg:
        return "STRESS"

    if carry_neg:
        return "NEGATIVE_CARRY"
    if pos_extreme:
        return "CROWDED_CARRY"
    return "CALM_CARRY"

df["regime"] = df.apply(classify, axis=1)

# ----------------------------------------------------------------------
# Validation checks
# ----------------------------------------------------------------------
print("\nRegime distribution:")
regime_counts = df["regime"].value_counts()
print(regime_counts)
print(f"\nAs percentages:")
print((regime_counts / len(df) * 100).round(1))

# Validate March 2020 classification
march_2020 = df.loc["2020-03-01":"2020-04-15", "regime"]
print(f"\nMarch 2020 regime breakdown (the dash-for-cash period):")
print(march_2020.value_counts())

# Validate March 2023 (SVB) classification
march_2023 = df.loc["2023-03-01":"2023-04-01", "regime"]
print(f"\nMarch 2023 regime breakdown (SVB / banking stress):")
print(march_2023.value_counts())

# Validate Aug 2024 (yen carry unwind) classification
aug_2024 = df.loc["2024-07-25":"2024-08-15", "regime"]
print(f"\nAug 2024 regime breakdown (carry trade unwind):")
print(aug_2024.value_counts())

df["regime_change"] = df["regime"] != df["regime"].shift(1)
print(f"\nTotal regime transitions: {df['regime_change'].sum() - 1}")

# ----------------------------------------------------------------------
# Save
# ----------------------------------------------------------------------
df.to_parquet("regime_panel.parquet")
df.to_csv("regime_panel.csv")
print("\nSaved to regime_panel.parquet and regime_panel.csv")

# ----------------------------------------------------------------------
# Plot
# ----------------------------------------------------------------------
regime_colors = {
    "CALM_CARRY": "#2ecc71",
    "CROWDED_CARRY": "#f39c12",
    "NEGATIVE_CARRY": "#3498db",
    "STRESS": "#e74c3c",
    "WARMUP": "#bdc3c7",
}

def shade_regimes(ax, df):
    df_clean = df.dropna(subset=["regime"])
    current_regime = None
    start_date = None
    for date, regime in df_clean["regime"].items():
        if regime != current_regime:
            if current_regime is not None and current_regime != "WARMUP":
                ax.axvspan(start_date, date,
                          color=regime_colors[current_regime], alpha=0.2)
            current_regime = regime
            start_date = date
    if current_regime is not None and current_regime != "WARMUP":
        ax.axvspan(start_date, df_clean.index[-1],
                  color=regime_colors[current_regime], alpha=0.2)

fig, axes = plt.subplots(5, 1, figsize=(14, 13), sharex=True)

shade_regimes(axes[0], df)
axes[0].plot(df.index, df["yield_10y"], color="black", linewidth=1)
axes[0].set_ylabel("10Y Yield (%)")
axes[0].set_title("Treasury Market Stress Regimes")
axes[0].grid(True, alpha=0.3)

shade_regimes(axes[1], df)
axes[1].plot(df.index, df["net_carry"], color="black", linewidth=1)
axes[1].axhline(0, color="red", linewidth=0.5, linestyle="--")
axes[1].set_ylabel("Net Carry (pts)")
axes[1].grid(True, alpha=0.3)

shade_regimes(axes[2], df)
axes[2].plot(df.index, df["pos_zscore"], color="black", linewidth=1)
axes[2].axhline(POS_EXTREME, color="red", linewidth=0.5, linestyle="--",
                label=f"Extreme threshold ({POS_EXTREME})")
axes[2].set_ylabel("Positioning Z-Score (60D)")
axes[2].legend(loc="best", fontsize=8)
axes[2].grid(True, alpha=0.3)

shade_regimes(axes[3], df)
axes[3].plot(df.index, df["rate_vol"], color="black", linewidth=1)
axes[3].axhline(VOL_HIGH, color="orange", linewidth=0.5, linestyle="--",
                label=f"High (85th pct)")
axes[3].axhline(VOL_EXTREME, color="red", linewidth=0.5, linestyle="--",
                label=f"Extreme (95th pct)")
axes[3].set_ylabel("Rate Vol (21D stdev)")
axes[3].legend(loc="best", fontsize=8)
axes[3].grid(True, alpha=0.3)

shade_regimes(axes[4], df)
axes[4].plot(df.index, df["sofr_iorb_spread"] * 100, color="black", linewidth=1)
axes[4].axhline(FUNDING_STRESS * 100, color="red", linewidth=0.5, linestyle="--",
                label=f"Stress threshold ({FUNDING_STRESS*100:.0f} bps)")
axes[4].axhline(0, color="grey", linewidth=0.5)
axes[4].set_ylabel("SOFR-IORB (bps)")
axes[4].legend(loc="best", fontsize=8)
axes[4].set_xlabel("Date")
axes[4].grid(True, alpha=0.3)

legend_patches = [mpatches.Patch(color=c, alpha=0.4, label=r)
                  for r, c in regime_colors.items() if r != "WARMUP"]
fig.legend(handles=legend_patches, loc="upper right",
           bbox_to_anchor=(0.98, 0.98), ncol=4, fontsize=9)

plt.tight_layout(rect=[0, 0, 1, 0.97])
plt.savefig("04_stress_regimes.png", dpi=150)
plt.show()
print("\nPlot saved as 04_stress_regimes.png")