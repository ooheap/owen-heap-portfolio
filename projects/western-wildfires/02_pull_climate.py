"""
Stage 2: Pull the climate conditions that set up each fire season.

1. Snowpack - USDA NRCS SNOTEL network. April 1 snow water equivalent (SWE)
   at every SNOTEL station in the 11 Western states. April 1 is the
   traditional "peak snowpack" benchmark used by water managers.

   Stations come and go over the decades, so raw averages would drift as the
   network changes. Instead each station gets its own long-term median
   ("normal"), and a state's snowpack is the total SWE at its stations divided
   by the total of their normals. ("Idaho's snowpack was 70% of normal.")

2. Temperature, precipitation and drought - NOAA nClimDiv statewide monthly
   series (maximum temperature, precipitation, Palmer Drought Severity Index).

Results are cached as parquet files.
"""

import io
import os
import time

import numpy as np
import pandas as pd
import requests

WEST = ["AZ", "CA", "CO", "ID", "MT", "NM", "NV", "OR", "UT", "WA", "WY"]
FIRST_YEAR, LAST_YEAR = 1991, 2026  # 1991 gives a "previous year" for 1992

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
SNOW_PATH = os.path.join(DATA, "snowpack.parquet")
CLIM_PATH = os.path.join(DATA, "climate_monthly.parquet")

AWDB = "https://wcc.sc.egov.usda.gov/awdbRestApi/services/v1/data"
NCEI = "https://www.ncei.noaa.gov/monitoring-content/data/us/climdiv/monthly/current"

# NOAA's own state numbering in the climate-division files
NOAA_STATE_CODE = {"AZ": 2, "CA": 4, "CO": 5, "ID": 10, "MT": 24, "NV": 26,
                   "NM": 29, "OR": 35, "UT": 42, "WA": 45, "WY": 48}
NOAA_ELEMENTS = {"tmax": "tmaxst", "pcpn": "pcpnst", "pdsi": "pdsist"}


def get(url, params=None, timeout=300):
    for attempt in range(4):
        try:
            r = requests.get(url, params=params, timeout=timeout)
            r.raise_for_status()
            return r
        except Exception as e:
            if attempt == 3:
                raise
            print(f"  retry ({e})")
            time.sleep(2 ** attempt * 3)


# ---------------------------------------------------------------- snowpack
def pull_snowpack() -> pd.DataFrame:
    rows = []
    for st in WEST:
        print(f" SNOTEL {st}")
        r = get(AWDB, {
            "stationTriplets": f"*:{st}:SNTL", "elements": "WTEQ",
            "duration": "SEMIMONTHLY",
            "beginDate": f"{FIRST_YEAR}-03-01", "endDate": f"{LAST_YEAR}-04-30",
        })
        for stn in r.json():
            for el in stn.get("data", []):
                for v in el.get("values", []):
                    # month 3, second half => value collected on April 1
                    if v.get("month") == 3 and str(v.get("monthPart")) == "2" \
                            and v.get("value") is not None:
                        rows.append((st, stn["stationTriplet"], v["year"], v["value"]))
    df = pd.DataFrame(rows, columns=["state", "station", "year", "swe_in"])

    # Keep stations with a long record so their "normal" is meaningful.
    n_years = df.groupby("station")["year"].transform("nunique")
    df = df[n_years >= 25].copy()

    median = df.groupby("station")["swe_in"].transform("median")
    df["swe_normal"] = median
    df = df[df["swe_normal"] > 1.0]  # skip stations usually snow-free by April 1
    # State value = total SWE across reporting stations / their total normal.
    # More stable than averaging per-station percentages, which explode at
    # low-snow stations and collapse to 0 when many stations melt out.
    out = (df.groupby(["state", "year"])
             .agg(swe=("swe_in", "sum"), normal=("swe_normal", "sum"),
                  snow_stations=("station", "nunique"))
             .reset_index())
    out["snow_pct_normal"] = 100 * out["swe"] / out["normal"]
    out = out.drop(columns=["swe", "normal"])
    return out


# ---------------------------------------------------------------- NOAA
def _noaa_file(element_code: str) -> str:
    procdate = get(f"{NCEI}/procdate.txt").text.strip()
    return f"{NCEI}/climdiv-{element_code}-v1.0.0-{procdate}"


def pull_noaa() -> pd.DataFrame:
    code_to_state = {v: k for k, v in NOAA_STATE_CODE.items()}
    frames = []
    for name, code in NOAA_ELEMENTS.items():
        print(f" NOAA {name}")
        txt = get(_noaa_file(code)).text
        # Fixed width: 3 state + 1 division + 2 element + 4 year, then 12 months
        raw = pd.read_fwf(io.StringIO(txt), widths=[3, 1, 2, 4] + [7] * 12,
                          header=None, dtype={0: int, 1: int, 2: int, 3: int})
        raw.columns = ["st", "div", "el", "year"] + list(range(1, 13))
        raw = raw[raw["st"].isin(code_to_state) & raw["year"].between(FIRST_YEAR, LAST_YEAR)]
        long = raw.melt(id_vars=["st", "year"], value_vars=list(range(1, 13)),
                        var_name="month", value_name=name)
        long[name] = long[name].astype(float).replace([-99.99, -9.99, -99.90], np.nan)
        long["state"] = long["st"].map(code_to_state)
        frames.append(long.drop(columns="st").set_index(["state", "year", "month"]))
    return pd.concat(frames, axis=1).reset_index()


def main():
    os.makedirs(DATA, exist_ok=True)
    if not os.path.exists(SNOW_PATH):
        snow = pull_snowpack()
        snow.to_parquet(SNOW_PATH, index=False)
        print(f"Saved {len(snow)} state-years of snowpack -> {SNOW_PATH}")
    if not os.path.exists(CLIM_PATH):
        clim = pull_noaa()
        clim.to_parquet(CLIM_PATH, index=False)
        print(f"Saved {len(clim)} state-months of climate -> {CLIM_PATH}")


if __name__ == "__main__":
    main()
