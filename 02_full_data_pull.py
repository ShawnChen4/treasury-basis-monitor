"""
02_full_data_pull.py

Pulls the core dataset for Treasury basis analysis:
  - 10Y Treasury yield (FRED: DGS10)
  - 10Y Treasury futures price (yfinance: ZN=F)
  - SOFR overnight rate (FRED: SOFR)
  - CFTC Leveraged Funds net position in 10Y Treasury futures

Joins everything onto a daily index and saves a clean panel to disk.
"""

import os
import io
import zipfile
import requests
import pandas as pd
import matplotlib.pyplot as plt
from fredapi import Fred
import yfinance as yf
from dotenv import load_dotenv

load_dotenv()
FRED_API_KEY = os.getenv("FRED_API_KEY")

if not FRED_API_KEY:
    raise ValueError("FRED_API_KEY not found. Check your .env file.")

START_DATE = "2020-01-01"
END_DATE = "2025-01-01"

fred = Fred(api_key=FRED_API_KEY)

# --- 1. 10Y Treasury yield ---
print("Pulling 10Y Treasury yield from FRED...")
ten_year_yield = fred.get_series(
    "DGS10", observation_start=START_DATE, observation_end=END_DATE
)
ten_year_yield.name = "yield_10y"
print(f"  {len(ten_year_yield)} observations.")

# --- 2. 10Y Treasury futures ---
print("Pulling 10Y Treasury futures (ZN=F) from yfinance...")
zn = yf.download("ZN=F", start=START_DATE, end=END_DATE, progress=False)
zn_close = zn["Close"].squeeze()
zn_close.name = "zn_price"
print(f"  {len(zn_close)} observations.")

# --- 3. SOFR ---
print("Pulling SOFR from FRED...")
sofr = fred.get_series("SOFR", observation_start=START_DATE, observation_end=END_DATE)
sofr.name = "sofr"
print(f"  {len(sofr)} observations.")

# --- 4. CFTC Leveraged Funds positioning in 10Y Treasury futures ---
# CFTC publishes the Traders in Financial Futures (TFF) report weekly.
# We pull the historical annual files and filter for the 10Y Note futures contract.

print("Pulling CFTC TFF historical data...")

def fetch_cftc_tff(years):
    """Download CFTC TFF futures-only annual ZIP files and concatenate."""
    frames = []
    for year in years:
        url = f"https://www.cftc.gov/files/dea/history/fut_fin_xls_{year}.zip"
        print(f"  Fetching {year}...")
        r = requests.get(url, timeout=30)
        r.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(r.content)) as z:
            # The zip contains an xls file - find it
            xls_name = [n for n in z.namelist() if n.lower().endswith(".xls")][0]
            with z.open(xls_name) as f:
                df = pd.read_excel(f)
                frames.append(df)
    return pd.concat(frames, ignore_index=True)

years_to_pull = list(range(2020, 2025))
cftc_raw = fetch_cftc_tff(years_to_pull)
print(f"  {len(cftc_raw)} total CFTC rows across all contracts.")

# Filter for 10Y Treasury Note futures
# The contract name in CFTC reports is "UST 10Y NOTE - CHICAGO BOARD OF TRADE"
ten_year_mask = cftc_raw["Market_and_Exchange_Names"].str.contains(
    "10Y NOTE", case=False, na=False
)
cftc_10y = cftc_raw[ten_year_mask].copy()
print(f"  {len(cftc_10y)} rows for 10Y Note futures.")

# Compute Leveraged Funds net position (long - short)
cftc_10y["lev_funds_net"] = (
    cftc_10y["Lev_Money_Positions_Long_All"]
    - cftc_10y["Lev_Money_Positions_Short_All"]
)

# Parse date and set as index
cftc_10y["date"] = pd.to_datetime(cftc_10y["Report_Date_as_MM_DD_YYYY"], format="%m/%d/%Y")

lev_funds_net = (
    cftc_10y.set_index("date")["lev_funds_net"]
    .sort_index()
    .rename("lev_funds_net_10y")
)
print(f"  Leveraged Funds net position series: {len(lev_funds_net)} weekly observations.")

# --- 5. Join everything onto a daily index ---
print("\nJoining all series...")

# Start with the daily series
df = pd.concat([ten_year_yield, zn_close, sofr], axis=1)

# CFTC is weekly; forward-fill onto daily index so each day has the most recent COT reading
df = df.join(lev_funds_net.reindex(df.index, method="ffill"))

# Drop rows where we don't have core data
df = df.dropna(subset=["yield_10y", "zn_price", "sofr"])

print(f"Final panel: {len(df)} daily rows")
print("\nHead:")
print(df.head())
print("\nTail:")
print(df.tail())

# --- 6. Save to disk ---
df.to_parquet("data_panel.parquet")
df.to_csv("data_panel.csv")  # human-readable backup
print("\nSaved to data_panel.parquet and data_panel.csv")

# --- 7. Quick sanity plot ---
fig, axes = plt.subplots(4, 1, figsize=(12, 10), sharex=True)

axes[0].plot(df.index, df["yield_10y"], color="tab:blue")
axes[0].set_ylabel("10Y Yield (%)")
axes[0].set_title("Core Data Panel")
axes[0].grid(True, alpha=0.3)

axes[1].plot(df.index, df["zn_price"], color="tab:red")
axes[1].set_ylabel("ZN Price")
axes[1].grid(True, alpha=0.3)

axes[2].plot(df.index, df["sofr"], color="tab:green")
axes[2].set_ylabel("SOFR (%)")
axes[2].grid(True, alpha=0.3)

axes[3].plot(df.index, df["lev_funds_net_10y"] / 1000, color="tab:purple")
axes[3].set_ylabel("Lev Funds Net (000s contracts)")
axes[3].axhline(0, color="black", linewidth=0.5)
axes[3].grid(True, alpha=0.3)
axes[3].set_xlabel("Date")

plt.tight_layout()
plt.savefig("02_data_panel.png", dpi=150)
plt.show()
print("\nPlot saved as 02_data_panel.png")