"""
Stage 6: Export data and map layers for the scrollytelling page
(stories/wildfire/).

Writes:
  stories/wildfire/data.json            every number the page shows
  stories/wildfire/assets/fires-*.webp  fire-perimeter rasters, transparent,
                                        aligned to the SVG state outlines in
                                        data.json (same projection and extent)

Nothing on the page is typed in by hand: if a figure is on screen it comes
from this file.
"""

import json
import os

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from shapely.geometry import MultiPolygon, Polygon

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
STORY = os.path.join(HERE, "..", "..", "stories", "wildfire")
EQUAL_AREA = 5070
VIEW_W = 1000  # SVG viewBox width; height follows the West's aspect ratio
RASTER_W = 2000  # fire layers are rendered at 2x the viewBox for sharp edges

DECADES = [("1990s", 1992, 1999, "#7a3214"), ("2000s", 2000, 2009, "#b4471b"),
           ("2010s", 2010, 2019, "#e8692c"), ("2020s", 2020, 2026, "#ffb27a")]
FIRE_2020 = "#f0662a"


def project(states):
    minx, miny, maxx, maxy = states.total_bounds
    pad = (maxx - minx) * 0.01
    minx, miny, maxx, maxy = minx - pad, miny - pad, maxx + pad, maxy + pad
    scale = VIEW_W / (maxx - minx)
    view_h = round((maxy - miny) * scale)
    return (minx, miny, maxx, maxy), scale, view_h


def to_path(geom, bounds, scale) -> str:
    minx, _, _, maxy = bounds
    polys = geom.geoms if isinstance(geom, MultiPolygon) else [geom]
    out = []
    for p in polys:
        if p.area * scale * scale < 4:  # drop specks smaller than ~2px
            continue
        ring = np.asarray(p.exterior.coords)
        xs = (ring[:, 0] - minx) * scale
        ys = (maxy - ring[:, 1]) * scale
        pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
        out.append(f"M{pts}Z")
    return "".join(out)


def raster(perims, bounds, view_h, color, path):
    minx, miny, maxx, maxy = bounds
    h = round(view_h * RASTER_W / VIEW_W)
    fig = plt.figure(figsize=(RASTER_W / 100, h / 100), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(minx, maxx)
    ax.set_ylim(miny, maxy)
    ax.set_axis_off()
    if len(perims):
        perims.plot(ax=ax, color=color, linewidth=0)
    fig.savefig(path.replace(".webp", ".png"), transparent=True, dpi=100)
    plt.close(fig)
    from PIL import Image
    Image.open(path.replace(".webp", ".png")).save(path, lossless=True, quality=90, method=6)
    os.remove(path.replace(".webp", ".png"))


def main():
    os.makedirs(os.path.join(STORY, "assets"), exist_ok=True)
    t = pd.read_parquet(os.path.join(DATA, "state_season.parquet"))
    timing = pd.read_parquet(os.path.join(DATA, "season_timing.parquet"))
    f26 = pd.read_parquet(os.path.join(DATA, "forecast_2026.parquet"))
    with open(os.path.join(HERE, "output", "metrics.json")) as f:
        metrics = json.load(f)["metrics"]

    states = gpd.read_parquet(os.path.join(DATA, "states.parquet")).to_crs(EQUAL_AREA)
    states["geometry"] = states.geometry.simplify(3000)
    perims = gpd.read_parquet(os.path.join(DATA, "perimeters.parquet")).to_crs(EQUAL_AREA)
    perims["geometry"] = perims.geometry.buffer(0)
    perims = gpd.clip(perims, gpd.read_parquet(os.path.join(DATA, "states.parquet")).to_crs(EQUAL_AREA))

    bounds, scale, view_h = project(states)
    for name, a, b, color in DECADES:
        raster(perims[perims["year"].between(a, b)], bounds, view_h, color,
               os.path.join(STORY, "assets", f"fires-{name}.webp"))
    raster(perims[perims["year"] == 2020], bounds, view_h, FIRE_2020,
           os.path.join(STORY, "assets", "fires-2020.webp"))

    label_pts = {}
    for _, s in states.iterrows():
        p = s.geometry.representative_point()
        label_pts[s["state"]] = [round((p.x - bounds[0]) * scale, 1),
                                 round((bounds[3] - p.y) * scale, 1)]

    annual = t.groupby("year")["acres_burned"].sum()
    eras = [{"from": a, "to": b, "mean": round(annual.loc[a:b].mean() / 1e6, 2)}
            for a, b in [(1992, 2004), (2005, 2014), (2015, 2026)]]

    early = t[t["year"].between(1992, 2008)].groupby("state")["pct_burned"].mean()
    late = t[t["year"].between(2010, 2026)].groupby("state")["pct_burned"].mean()

    d = t.copy()
    d["snow"] = d["snow_pct_normal"].clip(0, 250)
    d["anom"] = d["log_acres"] - d.groupby("state")["log_acres"].transform("mean")
    corr_snow = float(np.corrcoef(d["snow"], d["anom"])[0, 1])
    corr_heat = float(np.corrcoef(d["summer_tmax_anom"], d["anom"])[0, 1])

    west_snow = t.groupby("year").apply(
        lambda g: (g["snow_pct_normal"] * g["state_acres"]).sum() / g["state_acres"].sum())
    spring = t.groupby("year")["spring_tmax_anom"].mean()

    rows26 = []
    for _, r in f26.iterrows():
        rows26.append({
            "state": r["state"],
            "actual": round(float(r["acres_burned"])),
            "forecast": round(float(10 ** r["pred_spring"])),
            "normal": round(float(10 ** r["normal_log_acres"])),
            "forecastRatio": round(float(10 ** (r["pred_spring"] - r["normal_log_acres"])), 2),
            "actualRatio": round(float(10 ** (r["log_acres"] - r["normal_log_acres"])), 2),
        })

    out = {
        "map": {
            "viewBox": [0, 0, VIEW_W, view_h],
            "states": {s["state"]: to_path(s.geometry, bounds, scale) for _, s in states.iterrows()},
            "labels": label_pts,
            "names": dict(zip(states["state"], states["state_name"])),
        },
        "annual": [{"year": int(y), "acres": round(float(v))} for y, v in annual.items()],
        "eras": eras,
        "record": {"year": int(annual.idxmax()), "acres": round(float(annual.max()))},
        "timing": [{"year": int(r.year), "p10": round(r.p10_doy), "p50": round(r.p50_doy),
                    "p90": round(r.p90_doy)} for r in timing.itertuples()],
        "timingEras": {
            "earlyStart": round(timing[timing.year <= 2004]["p10_doy"].mean()),
            "lateStart": round(timing[timing.year >= 2015]["p10_doy"].mean()),
            "earlyEnd": round(timing[timing.year <= 2004]["p90_doy"].mean()),
            "lateEnd": round(timing[timing.year >= 2015]["p90_doy"].mean()),
        },
        "states": [{"state": s, "early": round(float(early[s]), 3), "late": round(float(late[s]), 3)}
                   for s in late.sort_values(ascending=False).index],
        "scatter": [{"s": round(float(r.snow), 1), "h": round(float(r.summer_tmax_anom), 2),
                     "a": round(float(r.anom), 3)} for r in d.itertuples()],
        "corr": {"snow": round(corr_snow, 2), "heat": round(corr_heat, 2)},
        "skill": {k: metrics[k] for k in ["baseline", "spring", "hindsight"]},
        "y2026": {
            "westSnowPct": round(float(west_snow[2026])),
            "prevLowSnowPct": round(float(west_snow.drop(2026).min())),
            "prevLowSnowYear": int(west_snow.drop(2026).idxmin()),
            "springAnomF": round(float(spring[2026]), 1),
            "forecastTotal": metrics["spring"]["test_2026_west_acres_pred"],
            "actualTotal": metrics["test_2026_west_acres_actual"],
            "actualRank": int(annual.rank(ascending=False)[2026]),
            "years": int(annual.size),
            "states": rows26,
        },
    }
    with open(os.path.join(STORY, "data.json"), "w") as f:
        json.dump(out, f, separators=(",", ":"))
    print("data.json", os.path.getsize(os.path.join(STORY, "data.json")) // 1024, "KB")


if __name__ == "__main__":
    main()
