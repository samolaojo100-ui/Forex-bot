import requests
import pandas as pd

from config import (
    TWELVEDATA_API_KEY,
    OUTPUT_SIZE,
)


# ======================================================
# Twelve Data API
# ======================================================

BASE_URL = "https://api.twelvedata.com/time_series"


# ======================================================
# Download Market Data
# ======================================================

def download_data(
    symbol,
    interval="1h",
    outputsize=None,
):
    """
    Download OHLC market data from Twelve Data.

    outputsize:
        Optional number of candles requested.
        Falls back to OUTPUT_SIZE from config.py.
    """

    requested_output_size = (
        outputsize
        if outputsize is not None
        else OUTPUT_SIZE
    )

    params = {
        "symbol": symbol,
        "interval": interval,
        "outputsize": requested_output_size,
        "apikey": TWELVEDATA_API_KEY,
    }

    # ==================================================
    # API REQUEST
    # ==================================================

    try:

        response = requests.get(
            BASE_URL,
            params=params,
            timeout=20,
        )

        response.raise_for_status()

        data = response.json()

    except Exception as e:

        print(
            "TwelveData connection error:",
            e,
        )

        return None

    # ==================================================
    # API ERROR
    # ==================================================

    if "status" in data:

        if data["status"] == "error":

            print(
                "TwelveData error:",
                data.get("message"),
            )

            return None

    # ==================================================
    # NO DATA
    # ==================================================

    if "values" not in data:

        print(
            "No market data returned"
        )

        return None

    # ==================================================
    # JSON -> DATAFRAME
    # ==================================================

    df = pd.DataFrame(
        data["values"]
    )

    if df.empty:

        print(
            "Market data dataframe is empty"
        )

        return None

    # ==================================================
    # DATETIME
    # ==================================================

    if "datetime" in df.columns:

        df["datetime"] = pd.to_datetime(
            df["datetime"],
            errors="coerce",
        )

    # ==================================================
    # NEWEST LAST
    # ==================================================

    if "datetime" in df.columns:

        df = (
            df
            .sort_values(
                "datetime"
            )
            .reset_index(
                drop=True
            )
        )

    # ==================================================
    # NUMERIC OHLC CONVERSION
    # ==================================================

    columns = [
        "open",
        "high",
        "low",
        "close",
    ]

    for col in columns:

        if col in df.columns:

            df[col] = pd.to_numeric(
                df[col],
                errors="coerce",
            )

    # ==================================================
    # VOLUME
    # ==================================================
    # Twelve Data forex responses may provide no volume.
    # Add a neutral placeholder so the indicator engine
    # can operate on forex OHLC data.

    if "volume" in df.columns:

        df["volume"] = pd.to_numeric(
            df["volume"],
            errors="coerce",
        )

        df["volume"] = (
            df["volume"]
            .fillna(0.0)
        )

    else:

        df["volume"] = 1.0

    # ==================================================
    # DROP INVALID OHLC ROWS
    # ==================================================

    df = df.dropna(
        subset=[
            "open",
            "high",
            "low",
            "close",
        ]
    )

    # ==================================================
    # RESET INDEX
    # ==================================================

    df = df.reset_index(
        drop=True
    )

    return df


# ======================================================
# Compatibility Function
# Used by:
# test_bos.py
# signal engine
# bot.py
# ======================================================

def get_market_data(
    symbol,
    interval="1h",
    outputsize=None,
):
    """
    Compatibility wrapper around download_data().
    """

    return download_data(
        symbol=symbol,
        interval=interval,
        outputsize=outputsize,
    )


# ======================================================
# TEST
# ======================================================

if __name__ == "__main__":

    symbol = "EUR/USD"
    interval = "1h"

    df = get_market_data(
        symbol=symbol,
        interval=interval,
        outputsize=200,
    )

    if df is not None:

        print("=" * 50)
        print("MARKET DATA OK")
        print("=" * 50)

        print(
            f"Candles: {len(df)}"
        )

        print()
        print(
            df.head()
        )

        print()
        print(
            df.tail()
        )

    else:

        print(
            "FAILED TO DOWNLOAD DATA"
        )