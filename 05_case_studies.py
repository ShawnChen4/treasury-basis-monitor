"""
05_case_studies.py

Three focused case studies on the regime panel:

1. March 2020 dash-for-cash and Fed intervention
2. March 2023 banking stress (SVB collapse)
3. The 2022-2024 basis trade buildup

Each produces a focused chart and prints a quantitative summary.
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import matplotlib.patches as mpatches

df = pd.read_parquet("regime_panel.parquet")
print(f"Loaded panel: {len(df)} rows")

# Color palette consistent with regime classification
regime_colors = {
    "CALM_CARRY": "#2ecc71",
    "CROWDED_CARRY": "#f39c12",
    "NEGATIVE_CARRY": "#3498db",
    "STRESS": "#e74c3c",
    "WARMUP": "#bdc3c7",
}


def shade_regimes(ax, df_window):
    """Shade the background of an axis by regime."""
    current_regime = None
    start_date = None
    for date, regime in df_window["regime"].items():
        if regime != current_regime:
            if current_regime is not None and current_regime != "WARMUP":
                ax.axvspan(start_date, date,
                           color=regime_colors[current_regime], alpha=0.2)
            current_regime = regime
            start_date = date
    if current_regime is not None and current_regime != "WARMUP":
        ax.axvspan(start_date, df_window.index[-1],
                   color=regime_colors[current_regime], alpha=0.2)


def case_study_summary(df_window, name):
    """Print quantitative summary stats for a case-study window."""
    print(f"\n{'='*60}")
    print(f"CASE STUDY: {name}")
    print(f"Window: {df_window.index.min().date()} to {df_window.index.max().date()} ({len(df_window)} days)")
    print(f"{'='*60}")

    print(f"\nRegime breakdown:")
    print(df_window["regime"].value_counts())

    print(f"\n10Y Yield:")
    print(f"  Range: {df_window['yield_10y'].min():.2f}% - {df_window['yield_10y'].max():.2f}%")
    print(f"  Move:  {df_window['yield_10y'].iloc[-1] - df_window['yield_10y'].iloc[0]:+.2f}%")

    print(f"\nRate vol (21D stdev):")
    print(f"  Peak: {df_window['rate_vol'].max():.4f}")
    print(f"  Mean: {df_window['rate_vol'].mean():.4f}")

    print(f"\nSOFR-IORB spread (bps):")
    print(f"  Peak: {df_window['sofr_iorb_spread'].max() * 100:+.1f} bps")
    print(f"  Mean: {df_window['sofr_iorb_spread'].mean() * 100:+.1f} bps")

    print(f"\nNet carry (price pts):")
    print(f"  Range: {df_window['net_carry'].min():+.3f} to {df_window['net_carry'].max():+.3f}")

    if df_window["lev_funds_net_10y"].notna().any():
        print(f"\nLeveraged Funds net position (000s contracts):")
        start_pos = df_window["lev_funds_net_10y"].dropna().iloc[0] / 1000
        end_pos = df_window["lev_funds_net_10y"].dropna().iloc[-1] / 1000
        print(f"  Start: {start_pos:+.0f}K")
        print(f"  End:   {end_pos:+.0f}K")
        print(f"  Change: {end_pos - start_pos:+.0f}K")


def plot_case_study(df_window, title, filename, key_dates=None):
    """Standardized 4-panel case study plot."""
    fig, axes = plt.subplots(4, 1, figsize=(13, 10), sharex=True)

    # Panel 1: 10Y yield
    shade_regimes(axes[0], df_window)
    axes[0].plot(df_window.index, df_window["yield_10y"], color="black", linewidth=1.2)
    axes[0].set_ylabel("10Y Yield (%)")
    axes[0].set_title(title, fontsize=13, fontweight="bold")
    axes[0].grid(True, alpha=0.3)

    # Panel 2: Rate vol
    shade_regimes(axes[1], df_window)
    axes[1].plot(df_window.index, df_window["rate_vol"], color="black", linewidth=1.2)
    axes[1].set_ylabel("Rate Vol (21D)")
    axes[1].grid(True, alpha=0.3)

    # Panel 3: SOFR-IORB spread
    shade_regimes(axes[2], df_window)
    axes[2].plot(df_window.index, df_window["sofr_iorb_spread"] * 100,
                 color="black", linewidth=1.2)
    axes[2].axhline(0, color="grey", linewidth=0.5)
    axes[2].set_ylabel("SOFR-IORB (bps)")
    axes[2].grid(True, alpha=0.3)

    # Panel 4: Leveraged funds positioning
    shade_regimes(axes[3], df_window)
    axes[3].plot(df_window.index, df_window["lev_funds_net_10y"] / 1000,
                 color="black", linewidth=1.2)
    axes[3].axhline(0, color="grey", linewidth=0.5)
    axes[3].set_ylabel("Lev Funds Net (000s)")
    axes[3].set_xlabel("Date")
    axes[3].grid(True, alpha=0.3)

    # Annotate key dates if provided
    if key_dates:
        for date_str, label in key_dates:
            d = pd.Timestamp(date_str)
            if d >= df_window.index.min() and d <= df_window.index.max():
                for ax in axes:
                    ax.axvline(d, color="black", linestyle=":", linewidth=1, alpha=0.6)
                axes[0].annotate(
                    label, xy=(d, axes[0].get_ylim()[1]),
                    xytext=(5, -15), textcoords="offset points",
                    fontsize=8, color="black",
                    bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="grey", alpha=0.8),
                )

    # Date formatting
    axes[3].xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))

    legend_patches = [mpatches.Patch(color=c, alpha=0.4, label=r)
                      for r, c in regime_colors.items() if r != "WARMUP"]
    fig.legend(handles=legend_patches, loc="upper right",
               bbox_to_anchor=(0.98, 0.98), ncol=4, fontsize=9)

    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plt.savefig(filename, dpi=150)
    plt.show()
    print(f"Plot saved: {filename}")


# ----------------------------------------------------------------------
# CASE STUDY 1: March 2020 dash-for-cash
# ----------------------------------------------------------------------
case1 = df.loc["2020-02-15":"2020-05-31"]
case_study_summary(case1, "March 2020 Dash-for-Cash")
plot_case_study(
    case1,
    "Case Study 1: March 2020 Dash-for-Cash & Fed Intervention",
    "05_case1_march2020.png",
    key_dates=[
        ("2020-03-09", "Italy lockdown"),
        ("2020-03-15", "Fed cuts to 0%"),
        ("2020-03-23", "Unlimited QE"),
    ],
)

# ----------------------------------------------------------------------
# CASE STUDY 2: March 2023 banking stress (SVB)
# ----------------------------------------------------------------------
case2 = df.loc["2023-02-01":"2023-05-15"]
case_study_summary(case2, "March 2023 Banking Stress (SVB)")
plot_case_study(
    case2,
    "Case Study 2: March 2023 Banking Stress (SVB Collapse)",
    "05_case2_svb.png",
    key_dates=[
        ("2023-03-08", "Silvergate"),
        ("2023-03-10", "SVB seized"),
        ("2023-03-12", "BTFP announced"),
        ("2023-03-19", "Credit Suisse"),
    ],
)

# ----------------------------------------------------------------------
# CASE STUDY 3: 2022-2024 basis trade buildup
# ----------------------------------------------------------------------
case3 = df.loc["2022-01-01":"2024-12-31"]
case_study_summary(case3, "2022-2024 Basis Trade Buildup")
plot_case_study(
    case3,
    "Case Study 3: The 2022-2024 Basis Trade Buildup",
    "05_case3_buildup.png",
    key_dates=[
        ("2022-03-16", "Fed liftoff"),
        ("2023-07-26", "Last Fed hike"),
        ("2024-09-18", "First Fed cut"),
    ],
)

# ----------------------------------------------------------------------
# Cross-case summary
# ----------------------------------------------------------------------
print(f"\n{'='*60}")
print("CROSS-CASE COMPARISON")
print(f"{'='*60}")

events = {
    "March 2020 dash-for-cash": case1,
    "March 2023 SVB stress": case2,
}

for name, window in events.items():
    stress_days = (window["regime"] == "STRESS").sum()
    pct = stress_days / len(window) * 100
    peak_vol = window["rate_vol"].max()
    peak_funding = window["sofr_iorb_spread"].max() * 100
    print(f"\n{name}:")
    print(f"  Stress days: {stress_days}/{len(window)} ({pct:.1f}%)")
    print(f"  Peak rate vol: {peak_vol:.4f}")
    print(f"  Peak SOFR-IORB: {peak_funding:+.1f} bps")

print("\nDone. All case study plots saved.")