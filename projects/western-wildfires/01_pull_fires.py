"""
Stage 1: Pull large-wildfire records for the 11 Western states.

Two sources, both published by the National Interagency Fire Center (NIFC)
as public ArcGIS feature services:

1. InFORM Fire Occurrence  -> one point per fire, with discovery date,
   state of origin, final size and cause. Used for acres burned, fire counts
   and season timing (1992 - present).
2. Fire perimeters (polygons) -> acres burned per state per year, and the
   map of where fires burned. InterAgency Fire Perimeter History covers
   1992-2024; the WFIGS perimeter layer covers the latest seasons.

Why both? The occurrence records under-count non-federal fires before the
mid-2000s, so acres burned are measured from the mapped fire outlines.
Discovery dates only exist in the occurrence records, so season timing
comes from there.

"Large fire" = 1,000+ acres. Small fires are far more numerous but are
reported inconsistently over time; large fires are tracked reliably and
account for the vast majority of acres burned.

Results are cached as parquet files so the pull only runs once.
"""

import os
import time

import geopandas as gpd
import pandas as pd
import requests

BASE = "https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services"
OCCURRENCE_URL = f"{BASE}/InFORM_FireOccurrence_Public/FeatureServer/0/query"
PERIMETER_URL = f"{BASE}/InterAgencyFirePerimeterHistory_All_Years_View/FeatureServer/0/query"
PERIMETER_2020S_URL = f"{BASE}/InterAgencyFirePerimeterHistory_2020s_Read_Only/FeatureServer/0/query"
WFIGS_PERIM_URL = f"{BASE}/WFIGS_Interagency_Perimeters/FeatureServer/0/query"
STATES_URL = ("https://raw.githubusercontent.com/PublicaMundi/MappingAPI/"
              "master/data/geojson/us-states.json")
STATE_ABBR = {"Arizona": "AZ", "California": "CA", "Colorado": "CO", "Idaho": "ID",
              "Montana": "MT", "New Mexico": "NM", "Nevada": "NV", "Oregon": "OR",
              "Utah": "UT", "Washington": "WA", "Wyoming": "WY"}

WEST = ["AZ", "CA", "CO", "ID", "MT", "NM", "NV", "OR", "UT", "WA", "WY"]
MIN_ACRES = 1000
FIRST_YEAR = 1992

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
FIRES_PATH = os.path.join(DATA, "fires.parquet")
PERIMS_PATH = os.path.join(DATA, "perimeters.parquet")
STATES_PATH = os.path.join(DATA, "states.parquet")


def query_all(url: str, params: dict, page_size: int = 2000) -> list[dict]:
    """Page through an ArcGIS query endpoint and return every feature."""
    features, offset = [], 0
    while True:
        p = dict(params, resultOffset=offset, resultRecordCount=page_size)
        for attempt in range(4):
            try:
                r = requests.get(url, params=p, timeout=180)
                r.raise_for_status()
                d = r.json()
                if "error" in d:
                    raise RuntimeError(d["error"])
                break
            except Exception as e:  # network hiccups: back off and retry
                if attempt == 3:
                    raise
                print(f"  retry ({e})")
                time.sleep(2 ** attempt * 2)
        batch = d.get("features", [])
        features += batch
        print(f"  {len(features):,} rows")
        if not d.get("exceededTransferLimit") and len(batch) < page_size:
            return features
        offset += len(batch)


def pull_occurrence() -> pd.DataFrame:
    states = ",".join(f"'US-{s}'" for s in WEST)
    where = (
        f"IncidentSize >= {MIN_ACRES} AND POOState IN ({states}) "
        f"AND IncidentTypeCategory = 'WF' AND CalendarYear >= {FIRST_YEAR}"
    )
    fields = [
        "UniqueFireIdentifier", "IncidentName", "POOState", "CalendarYear",
        "FireDiscoveryDateTime", "FireOutDateTime", "IncidentSize",
        "FireCauseGeneralID", "InitialLatitude", "InitialLongitude",
        "PredominantFuelGroup",
    ]
    feats = query_all(OCCURRENCE_URL, {
        "where": where, "outFields": ",".join(fields),
        "returnGeometry": "false", "orderByFields": "OBJECTID", "f": "json",
    })
    df = pd.DataFrame([f["attributes"] for f in feats])
    for c in ["FireDiscoveryDateTime", "FireOutDateTime"]:
        df[c] = pd.to_datetime(df[c], unit="ms", errors="coerce")
    df["state"] = df["POOState"].str.replace("US-", "", regex=False)
    df = df.rename(columns={"CalendarYear": "year", "IncidentSize": "acres"})

    # The same fire can be reported by more than one agency; keep one record
    # per unique fire ID (the largest reported size).
    df = (df.sort_values("acres", ascending=False)
            .drop_duplicates("UniqueFireIdentifier"))
    return df.reset_index(drop=True)


def _geojson(url: str, params: dict) -> gpd.GeoDataFrame | None:
    """Page through a polygon layer as GeoJSON."""
    parts, offset = [], 0
    while True:
        p = dict(params, resultOffset=offset, resultRecordCount=1000, f="geojson")
        for attempt in range(4):
            try:
                r = requests.get(url, params=p, timeout=300)
                r.raise_for_status()
                gj = r.json()
                break
            except Exception as e:
                if attempt == 3:
                    raise
                print(f"  retry ({e})")
                time.sleep(2 ** attempt * 2)
        feats = gj.get("features", [])
        if feats:
            parts.append(gpd.GeoDataFrame.from_features(feats, crs=4326))
        if len(feats) < 1000:
            break
        offset += len(feats)
    return pd.concat(parts, ignore_index=True) if parts else None


def pull_perimeters() -> gpd.GeoDataFrame:
    """Fire outlines, 1992 - present, from three NIFC layers.

    The perimeter layers have no reliable state field, so we filter with a
    bounding box around the West and assign area to states later by
    intersecting with state boundaries. Geometry is simplified on the server
    (~200 m) - plenty for state-level acreage and regional maps.
    """
    common = {
        "geometry": "-125,31,-102,49.5", "geometryType": "esriGeometryEnvelope",
        "inSR": "4326", "spatialRel": "esriSpatialRelIntersects",
        "outSR": "4326", "maxAllowableOffset": "0.002", "orderByFields": "OBJECTID",
    }
    def history(url, year):
        return url, (f"FIRE_YEAR_INT = {year} AND GIS_ACRES >= {MIN_ACRES}",
                     "INCIDENT,GIS_ACRES,UNQE_FIRE_ID", "GIS_ACRES")

    def wfigs(year):
        return WFIGS_PERIM_URL, (
            f"poly_GISAcres >= {MIN_ACRES} AND attr_IncidentTypeCategory = 'WF' "
            f"AND attr_FireDiscoveryDateTime >= TIMESTAMP '{year}-01-01 00:00:00' "
            f"AND attr_FireDiscoveryDateTime < TIMESTAMP '{year + 1}-01-01 00:00:00'",
            "poly_IncidentName,poly_GISAcres,attr_UniqueFireIdentifier", "poly_GISAcres")

    frames = []
    for year in range(FIRST_YEAR, 2027):
        # 2020-2024 appear in both the history layer and WFIGS, and each misses
        # some fires. Taking both is safe: overlapping outlines are merged
        # before area is measured, so nothing is counted twice.
        if year <= 2019:
            sources = [history(PERIMETER_URL, year)]
        elif year <= 2024:
            sources = [history(PERIMETER_2020S_URL, year), wfigs(year)]
        else:
            sources = [wfigs(year)]
        for url, (where, fields, acres) in sources:
            g = _geojson(url, dict(common, where=where, outFields=fields))
            if g is None:
                continue
            g = g.rename(columns={acres: "reported_acres", "poly_IncidentName": "INCIDENT",
                                  "attr_UniqueFireIdentifier": "UNQE_FIRE_ID"})
            g["year"] = year
            g["source"] = "WFIGS" if url == WFIGS_PERIM_URL else "History"
            frames.append(g[["INCIDENT", "UNQE_FIRE_ID", "reported_acres", "year",
                             "source", "geometry"]])
            print(f" perimeters {year} ({frames[-1].source.iat[0]}): {len(g)}")
    gdf = gpd.GeoDataFrame(pd.concat(frames, ignore_index=True), crs=4326)
    gdf = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty]
    # Hand-drawn perimeters often self-intersect; buffer(0) repairs polygons.
    gdf["geometry"] = gdf.geometry.buffer(0)
    return gdf[~gdf.geometry.is_empty]


def pull_states() -> gpd.GeoDataFrame:
    """US state boundaries (public-domain Census-derived GeoJSON)."""
    g = gpd.read_file(STATES_URL)
    g = g.rename(columns={"name": "state_name"})
    g["state"] = g["state_name"].map(STATE_ABBR)
    return g[g["state"].isin(WEST)][["state", "state_name", "geometry"]].to_crs(4326)


def main():
    os.makedirs(DATA, exist_ok=True)
    if not os.path.exists(FIRES_PATH):
        print("Pulling fire occurrence ...")
        fires = pull_occurrence()
        fires.to_parquet(FIRES_PATH, index=False)
        print(f"Saved {len(fires):,} large fires -> {FIRES_PATH}")
    if not os.path.exists(PERIMS_PATH):
        print("Pulling perimeters ...")
        perims = pull_perimeters()
        perims.to_parquet(PERIMS_PATH, index=False)
        print(f"Saved {len(perims):,} perimeters -> {PERIMS_PATH}")
    if not os.path.exists(STATES_PATH):
        pull_states().to_parquet(STATES_PATH, index=False)


if __name__ == "__main__":
    main()
