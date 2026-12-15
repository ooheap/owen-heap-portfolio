"""
Stage 3: Build the analysis tables.

state_season.parquet  - one row per state per year (11 states x 1992-2026):
    acres_burned      area inside the state burned by 1,000+ acre fires,
                      measured from merged fire outlines (no double counting)
    pct_burned        acres_burned as a share of the state's land area
    snow_pct_normal   April 1 snowpack, % of normal
    spring_tmax_anom  Mar-May average daily high vs the state's 1991-2020 normal (deg F)
    summer_tmax_anom  Jun-Aug, same idea (only known after the season)
    winter_pcpn_pct   Oct-Mar precipitation, % of normal
    may_pdsi          Palmer Drought Severity Index in May (negative = drought)
    prev_log_acres    last year's log10 acres burned in the state

season_timing.parquet - one row per year for the whole West:
    p10_doy / p50_doy / p90_doy  day of year by which 10/50/90% of large fires
                                 had been discovered
    window_days       p90 - p10, the length of the core fire season
"""

import os

import geopandas as gpd
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
EQUAL_AREA = 5070          # USA Contiguous Albers - areas in square meters
SQM_PER_ACRE = 4046.856
NORMAL_YEARS = (1991, 2020)


def burned_area_by_state(perims: gpd.GeoDataFrame, states: gpd.GeoDataFrame) -> pd.DataFrame:
    perims = perims.to_crs(EQUAL_AREA)
    states = states.to_crs(EQUAL_AREA)
    rows = []
    for year, g in perims.groupby("year"):
        footprint = gpd.GeoDataFrame(geometry=[g.union_all()], crs=EQUAL_AREA)
        inter = gpd.overlay(states, footprint, how="intersection")
        for _, r in inter.iterrows():
            rows.append((year, r["state"], r.geometry.area / SQM_PER_ACRE))
    out = pd.DataFrame(rows, columns=["year", "state", "acres_burned"])
    # A state with no large fires that year gets an explicit zero.
    full = pd.MultiIndex.from_product(
        [sorted(perims["year"].unique()), sorted(states["state"])], names=["year", "state"])
    out = out.set_index(["year", "state"]).reindex(full, fill_value=0).reset_index()
    land = (states.set_index("state").geometry.area / SQM_PER_ACRE).rename("state_acres")
    out = out.join(land, on="state")
    out["pct_burned"] = 100 * out["acres_burned"] / out["state_acres"]
    return out


def seasonal_climate(clim: pd.DataFrame) -> pd.DataFrame:
    c = clim.copy()
    # Oct-Dec precipitation counts toward the *next* year's winter.
    c["water_year"] = np.where(c["month"] >= 10, c["year"] + 1, c["year"])

    def season_mean(months, col, year_col="year"):
        return (c[c["month"].isin(months)].groupby(["state", year_col])[col]
                .mean().rename_axis(["state", "year"]))

    spring = season_mean([3, 4, 5], "tmax").rename("spring_tmax")
    summer = season_mean([6, 7, 8], "tmax").rename("summer_tmax")
    winter_p = (c[c["month"].isin([10, 11, 12, 1, 2, 3])]
                .groupby(["state", "water_year"])["pcpn"].sum()
                .rename_axis(["state", "year"]).rename("winter_pcpn"))
    pdsi = (c[c["month"] == 5].set_index(["state", "year"])["pdsi"].rename("may_pdsi"))
    df = pd.concat([spring, summer, winter_p, pdsi], axis=1).reset_index()

    normal = df[df["year"].between(*NORMAL_YEARS)].groupby("state").mean(numeric_only=True)
    df["spring_tmax_anom"] = df["spring_tmax"] - df["state"].map(normal["spring_tmax"])
    df["summer_tmax_anom"] = df["summer_tmax"] - df["state"].map(normal["summer_tmax"])
    df["winter_pcpn_pct"] = 100 * df["winter_pcpn"] / df["state"].map(normal["winter_pcpn"])
    return df[["state", "year", "spring_tmax_anom", "summer_tmax_anom",
               "winter_pcpn_pct", "may_pdsi"]]


def season_timing(fires: pd.DataFrame) -> pd.DataFrame:
    f = fires.dropna(subset=["FireDiscoveryDateTime"]).copy()
    f["doy"] = f["FireDiscoveryDateTime"].dt.dayofyear
    t = f.groupby("year")["doy"].quantile([0.10, 0.50, 0.90]).unstack()
    t.columns = ["p10_doy", "p50_doy", "p90_doy"]
    t["window_days"] = t["p90_doy"] - t["p10_doy"]
    t["n_fires"] = f.groupby("year").size()
    return t.reset_index()


def main():
    perims = gpd.read_parquet(os.path.join(DATA, "perimeters.parquet"))
    states = gpd.read_parquet(os.path.join(DATA, "states.parquet"))
    fires = pd.read_parquet(os.path.join(DATA, "fires.parquet"))
    snow = pd.read_parquet(os.path.join(DATA, "snowpack.parquet"))
    clim = pd.read_parquet(os.path.join(DATA, "climate_monthly.parquet"))

    burned = burned_area_by_state(perims, states)
    table = (burned
             .merge(snow[["state", "year", "snow_pct_normal"]], on=["state", "year"], how="left")
             .merge(seasonal_climate(clim), on=["state", "year"], how="left")
             .sort_values(["state", "year"]))
    table["log_acres"] = np.log10(table["acres_burned"] + 1)
    table["prev_log_acres"] = table.groupby("state")["log_acres"].shift(1)
    table.to_parquet(os.path.join(DATA, "state_season.parquet"), index=False)
    print(f"state_season: {len(table)} rows")
    print(table.groupby("year")["acres_burned"].sum().div(1e6).round(2).to_string())

    timing = season_timing(fires)
    timing.to_parquet(os.path.join(DATA, "season_timing.parquet"), index=False)
    print(timing.round(0).to_string())


if __name__ == "__main__":
    main()
