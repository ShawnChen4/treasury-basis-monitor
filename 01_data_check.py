"""
01_data_check.py

Pulls 10Y Treasury yield from FRED and 10Y Treasury futures from yfinance.
Plots them together to confirm data sources work.
"""

import os
import pandas as pd
import matplotlib.pyplot as plt
from fredapi import Fred
import yfinance as yf
from dotenv import load_dotenv

# Load API key from .env file
load_dotenv()
FRED_API_KEY = os.getenv("FRED_API_KEY")

if not FRED_API_KEY:
    raise ValueError("FRED_API_KEY not found. Check your .env file.")

# Date range for our pull
START_DATE = "2020-01-01"
END_DATE = "2025-01-01"

# --- Pull 10Y Treasury yield from FRED ---
print("Pulling 10Y Treasury yield from FRED...")
fred = Fred(api_key=FRED_API_KEY)
ten_year_yield = fred.get_series(
    "DGS10",
    observation_start=START_DATE,
    observation_end=END_DATE,
)
ten_year_yield.name = "10Y_Yield"
print(f"  Got {len(ten_year_yield)} observations.")

# --- Pull 10Y Treasury futures from yfinance ---
print("Pulling 10Y Treasury futures (ZN=F) from yfinance...")
zn_futures = yf.download(
    "ZN=F",
    start=START_DATE,
    end=END_DATE,
    progress=False,
)
# yfinance returns a multi-column DataFrame; we want the Close price
zn_close = zn_futures["Close"].squeeze()
zn_close.name = "ZN_Futures"
print(f"  Got {len(zn_close)} observations.")

# --- Join the two series on date ---
df = pd.concat([ten_year_yield, zn_close], axis=1)
df = df.dropna()
print(f"\nJoined DataFrame: {len(df)} rows after dropping NaNs")
print(df.head())
print(df.tail())

# --- Plot ---
fig, ax1 = plt.subplots(figsize=(12, 6))

color1 = "tab:blue"
ax1.set_xlabel("Date")
ax1.set_ylabel("10Y Yield (%)", color=color1)
ax1.plot(df.index, df["10Y_Yield"], color=color1, label="10Y Yield")
ax1.tick_params(axis="y", labelcolor=color1)

ax2 = ax1.twinx()
color2 = "tab:red"
ax2.set_ylabel("ZN Futures Price", color=color2)
ax2.plot(df.index, df["ZN_Futures"], color=color2, label="ZN Futures")
ax2.tick_params(axis="y", labelcolor=color2)

plt.title("10Y Treasury Yield vs ZN Futures Price")
fig.tight_layout()
plt.savefig("01_data_check.png", dpi=150)
plt.show()
print("\nPlot saved as 01_data_check.png")