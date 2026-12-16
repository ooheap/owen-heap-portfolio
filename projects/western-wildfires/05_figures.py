"""
Stage 5: Figures for the write-up (static PNGs in ../../assets/wildfire/).

One figure per story beat:
  fig1_hook_2020.png      the worst year on record, mapped
  fig2_acres_trend.png    acres burned per year, with era averages
  fig3_season_window.png  when large fires start, year by year
  fig4_map_by_period.png  where fires burned, colored by period
  fig4b_states.png        early vs recent share of each state burned
  fig5_drivers.png        snowpack vs summer heat
  fig6_skill.png          how much each model knows
  fig7_2026_reveal.png    2026: forecast vs what happened
"""

import json
import os

import geopandas as gpd
import matplotlib as mpl
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
import numpy as np
import pandas as pd
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.patches import Patch

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
FIGS = os.path.join(HERE, "..", "..", "assets", "wildfire")
EQUAL_AREA = 5070

# ---- style: matches the portfolio site (Inter, navy text, light grid)
TEXT, MUTED, GRID = "#1e293b", "#64748b", "#e2e8f0"
FIRE = "#e8651f"                    # single accent hue for "fire"
CONTEXT = "#cbd5e1"                 # gray for context marks
LAND = "#f1f3f6"
NAVY = "#1a3a5c"
PERIOD_RAMP = ["#f29560", "#e8651f", "#b8470f", "#7a2a05"]   # ordinal, validated
DIVERGING = ["#1757ac", "#84b9f3", "#e6e6e6", "#f29a8f", "#ec4647", "#a8191a"]

mpl.rcParams.update({
    "font.family": "Inter", "font.size": 11, "text.color": TEXT,
    "axes.labelcolor": MUTED, "axes.edgecolor": GRID, "xtick.color": MUTED,
    "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.axisbelow": True, "figure.dpi": 100, "savefig.dpi": 200,
    "savefig.bbox": "tight", "savefig.facecolor": "white",
    "axes.titlesize": 14, "axes.titleweight": "semibold", "axes.titlelocation": "left",
})


def title(ax, main, sub=None):
    ax.set_title(main, pad=26 if sub else 10)
    if sub:
        ax.text(0, 1.02, sub, transform=ax.transAxes, color=MUTED, fontsize=10.5, va="bottom")


def source(fig, text="Source: NIFC fire perimeters & occurrence records; analysis by Owen Heap", y=-0.02):
    fig.text(0.01, y, text, color=MUTED, fontsize=8.5, ha="left")


HALO = [pe.withStroke(linewidth=3, foreground="white")]


def load():
    t = pd.read_parquet(os.path.join(DATA, "state_season.parquet"))
    timing = pd.read_parquet(os.path.join(DATA, "season_timing.parquet"))
    states = gpd.read_parquet(os.path.join(DATA, "states.parquet")).to_crs(EQUAL_AREA)
    perims = gpd.read_parquet(os.path.join(DATA, "perimeters.parquet")).to_crs(EQUAL_AREA)
    perims["geometry"] = perims.geometry.buffer(0)  # reprojection can re-break outlines
    perims = gpd.clip(perims, states)  # drop the parts of fires outside the 11 states
    cv = pd.read_parquet(os.path.join(DATA, "cv_predictions.parquet"))
    f26 = pd.read_parquet(os.path.join(DATA, "forecast_2026.parquet"))
    with open(os.path.join(HERE, "output", "metrics.json")) as f:
        metrics = json.load(f)["metrics"]
    return t, timing, perims, states, cv, f26, metrics


def base_map(ax, states):
    states.plot(ax=ax, color=LAND, edgecolor="white", linewidth=1.2)
    ax.set_axis_off()


# ------------------------------------------------------------------ beat 1
def fig_hook(t, perims, states):
    yr = int(t.groupby("year")["acres_burned"].sum().idxmax())
    acres = t.loc[t["year"] == yr, "acres_burned"].sum()
    fig, ax = plt.subplots(figsize=(7, 7))
    base_map(ax, states)
    perims[perims["year"] == yr].plot(ax=ax, color=FIRE, linewidth=0)
    title(ax, f"{yr}: {acres / 1e6:.1f} million acres burned in the West",
          "Every fire over 1,000 acres that year. Together, larger than the state of Maryland.")
    source(fig)
    fig.savefig(os.path.join(FIGS, "fig1_hook_2020.png"))
    plt.close(fig)


# ------------------------------------------------------------------ beat 2
ERAS = [(1992, 2004), (2005, 2014), (2015, 2026)]


def fig_trend(t):
    tot = t.groupby("year")["acres_burned"].sum() / 1e6
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.bar(tot.index, tot.values, width=0.72, color=FIRE, edgecolor="white", linewidth=1)
    for a, b in ERAS:
        m = tot.loc[a:b].mean()
        ax.hlines(m, a - 0.4, b + 0.4, color=NAVY, linewidth=2)
        ax.text((a + b) / 2, m + 0.3, f"{a}–{b} avg: {m:.1f}M", ha="center",
                color=NAVY, fontsize=10, fontweight="semibold", path_effects=HALO)
    ax.set_ylabel("Million acres burned")
    ax.set_xlim(1991, 2027)
    ax.grid(axis="x", visible=False)
    title(ax, "The West now burns more than twice as much as it did in the 1990s",
          "Acres burned per year by fires over 1,000 acres, 11 Western states")
    source(fig)
    fig.savefig(os.path.join(FIGS, "fig2_acres_trend.png"))
    plt.close(fig)


# ------------------------------------------------------------------ beat 3
def fig_season(timing):
    fig, ax = plt.subplots(figsize=(10, 5.4))
    y = timing["year"]
    ax.vlines(y, timing["p10_doy"], timing["p90_doy"], color=FIRE, linewidth=6,
              alpha=0.85, capstyle="round")
    ax.scatter(y, timing["p50_doy"], s=22, color="white", edgecolor=NAVY, zorder=3,
               linewidth=1.2, label="Midpoint of the season")
    for a, b in ERAS:
        seg = timing[timing["year"].between(a, b)]
        for col in ["p10_doy", "p90_doy"]:
            ax.hlines(seg[col].mean(), a - 0.4, b + 0.4, color=NAVY, linewidth=1.5,
                      linestyle=(0, (3, 2)))
    early = timing[timing.year <= 2004]["p10_doy"].mean()
    late = timing[timing.year >= 2015]["p10_doy"].mean()
    ax.annotate(f"Season now starts ~{early - late:.0f} days earlier",
                xy=(2020.5, late), xytext=(2005, 105), color=NAVY, fontsize=10.5,
                fontweight="semibold", arrowprops=dict(arrowstyle="->", color=NAVY))
    months = pd.to_datetime([f"2001-{m:02d}-01" for m in range(4, 11)])
    ax.set_yticks(months.dayofyear, months.strftime("%b 1"))
    ax.set_ylim(95, 285)
    ax.invert_yaxis()
    ax.set_xlim(1991, 2027)
    ax.grid(axis="x", visible=False)
    ax.legend(loc="lower left", frameon=False, fontsize=9.5)
    title(ax, "Fire season starts earlier, but still ends around the same time",
          "Each bar spans the dates when the middle 80% of large fires started. "
          "Dashed lines: era averages")
    source(fig, "Source: NIFC InFORM fire occurrence records (fires over 1,000 acres); analysis by Owen Heap")
    fig.savefig(os.path.join(FIGS, "fig3_season_window.png"))
    plt.close(fig)


# ------------------------------------------------------------------ beat 4
PERIODS = [(1992, 1999, "1992–1999"), (2000, 2009, "2000s"),
           (2010, 2019, "2010s"), (2020, 2026, "2020–2026")]


def fig_map(perims, states):
    fig, ax = plt.subplots(figsize=(7.5, 7.6))
    base_map(ax, states)
    handles = []
    for (a, b, label), color in zip(PERIODS, PERIOD_RAMP):
        perims[perims["year"].between(a, b)].plot(ax=ax, color=color, linewidth=0)
        handles.append(Patch(color=color, label=label))
    states.boundary.plot(ax=ax, color="white", linewidth=0.6)
    for _, s in states.iterrows():
        p = s.geometry.representative_point()
        ax.text(p.x, p.y, s["state"], ha="center", va="center", color=TEXT, fontsize=9.5,
                fontweight="semibold", path_effects=HALO)
    ax.legend(handles=handles, loc="lower left", frameon=False, title="Year burned",
              title_fontsize=9.5, fontsize=9.5)
    title(ax, "Where the West has burned since 1992",
          "Outlines of every fire over 1,000 acres; newer fires drawn on top")
    source(fig)
    fig.savefig(os.path.join(FIGS, "fig4_map_by_period.png"))
    plt.close(fig)


def fig_states(t):
    early = t[t["year"].between(1992, 2008)].groupby("state")["pct_burned"].mean()
    late = t[t["year"].between(2010, 2026)].groupby("state")["pct_burned"].mean()
    names = t.drop_duplicates("state").set_index("state")
    d = pd.DataFrame({"early": early, "late": late}).sort_values("late")
    fig, ax = plt.subplots(figsize=(8.5, 5.6))
    yy = np.arange(len(d))
    ax.hlines(yy, d["early"], d["late"], color=CONTEXT, linewidth=2.5)
    ax.scatter(d["early"], yy, s=60, color=CONTEXT, edgecolor="white", linewidth=1.5,
               zorder=3, label="1992–2008")
    ax.scatter(d["late"], yy, s=70, color=FIRE, edgecolor="white", linewidth=1.5,
               zorder=3, label="2010–2026")
    for i, (s, r) in enumerate(d.iterrows()):
        ratio = r["late"] / r["early"] if r["early"] > 0 else np.nan
        ax.text(max(r["late"], r["early"]) + 0.03, i, f"{ratio:.1f}×", va="center",
                color=TEXT, fontsize=9.5)
    ax.set_yticks(yy, d.index)
    ax.set_xlabel("Average share of the state burned each year (%)")
    ax.grid(axis="y", visible=False)
    ax.legend(loc="lower right", frameon=False)
    title(ax, "Oregon, Washington and California drive most of the increase",
          "Average share of each state burned per year. Labels: recent ÷ earlier. "
          "Nevada now burns less")
    source(fig)
    fig.savefig(os.path.join(FIGS, "fig4b_states.png"))
    plt.close(fig)
    return d


# ------------------------------------------------------------------ beat 5
def fig_drivers(t):
    d = t.copy()
    d["snow"] = d["snow_pct_normal"].clip(0, 250)
    d["anom"] = d["log_acres"] - d.groupby("state")["log_acres"].transform("mean")
    fig, axes = plt.subplots(1, 2, figsize=(11, 5), sharey=True)
    panels = [("snow", "April 1 snowpack (% of normal)", "Winter snowpack"),
              ("summer_tmax_anom", "Summer daytime highs vs normal (°F)", "Summer heat")]
    for ax, (col, xlabel, name) in zip(axes, panels):
        ax.scatter(d[col], d["anom"], s=18, color=FIRE, alpha=0.45, linewidth=0)
        b, a = np.polyfit(d[col], d["anom"], 1)
        xs = np.linspace(d[col].min(), d[col].max(), 50)
        ax.plot(xs, a + b * xs, color=NAVY, linewidth=2)
        r = np.corrcoef(d[col], d["anom"])[0, 1]
        ax.text(0.03, 0.95, f"{name}\ncorrelation r = {r:.2f}", transform=ax.transAxes,
                va="top", fontsize=11, fontweight="semibold", color=NAVY)
        ax.set_xlabel(xlabel)
    ticks = [-3, -2, -1, 0, 1, 2]
    axes[0].set_yticks(ticks, ["1/1000×", "1/100×", "1/10×", "typical", "10×", "100×"])
    axes[0].set_ylim(-2.7, 2.2)
    axes[0].set_ylabel("Acres burned vs that state's typical year")
    fig.suptitle("Summer heat explains far more than winter snow", x=0.06, ha="left",
                 fontsize=14, fontweight="semibold", y=1.07)
    fig.text(0.06, 0.985, "Each dot is one state in one year, 1992–2026", color=MUTED,
             fontsize=10.5)
    source(fig, "Source: NIFC fire perimeters, USDA NRCS SNOTEL, NOAA nClimDiv; analysis by Owen Heap")
    fig.savefig(os.path.join(FIGS, "fig5_drivers.png"))
    plt.close(fig)


# ------------------------------------------------------------------ beat 6
def fig_skill(metrics):
    labels = {
        "baseline": "Typical year + long-run trend",
        "spring": "+ everything known by June 1\n(snowpack, spring heat, drought)",
        "hindsight": "+ the summer's actual heat\n(not knowable in advance)",
    }
    names = list(labels)
    vals = [metrics[n]["cv_r2"] for n in names]
    fig, ax = plt.subplots(figsize=(9, 3.8))
    colors = [CONTEXT, FIRE, "#f6c3a3"]
    yy = np.arange(len(names))[::-1]
    ax.barh(yy, vals, color=colors, height=0.55, edgecolor="white")
    for y, v, n in zip(yy, vals, names):
        ax.text(v + 0.008, y, f"{v:.2f}", va="center", fontsize=11, fontweight="semibold")
    ax.set_yticks(yy, [labels[n] for n in names])
    ax.set_xlim(0, 0.5)
    ax.set_xlabel("Share of year-to-year variation explained (cross-validated R²)")
    ax.grid(axis="y", visible=False)
    title(ax, "Spring conditions add almost nothing to a forecast",
          "Each model predicts every year it never saw during training (leave-one-year-out)")
    source(fig, y=-0.1)
    fig.savefig(os.path.join(FIGS, "fig6_skill.png"))
    plt.close(fig)


# ------------------------------------------------------------------ beat 7
RATIO_BINS = [0, 0.5, 0.8, 1.25, 2, 4, 1000]
RATIO_LABELS = ["< ½ of normal", "½–0.8×", "near normal", "1.25–2×", "2–4×", "> 4× normal"]


def fig_reveal(f26, states):
    d = f26.copy()
    d["forecast_ratio"] = 10 ** (d["pred_spring"] - d["normal_log_acres"])
    d["actual_ratio"] = 10 ** (d["log_acres"] - d["normal_log_acres"])
    g = states.merge(d, on="state")
    cmap = ListedColormap(DIVERGING)
    norm = BoundaryNorm(RATIO_BINS, cmap.N)
    fig, axes = plt.subplots(1, 2, figsize=(12, 7))
    for ax, col, name in [(axes[0], "forecast_ratio", "Forecast (made with spring data)"),
                          (axes[1], "actual_ratio", "What actually burned")]:
        g.plot(ax=ax, color=[cmap(norm(v)) for v in g[col]], edgecolor="white", linewidth=1.5)
        for _, s in g.iterrows():
            p = s.geometry.representative_point()
            ax.text(p.x, p.y, f"{s['state']}\n{s[col]:.1f}×", ha="center", va="center",
                    fontsize=9.5, color=TEXT, fontweight="semibold", path_effects=HALO)
        ax.set_axis_off()
        ax.set_title(name, fontsize=12.5, loc="center")
    handles = [Patch(color=c, label=l) for c, l in zip(DIVERGING, RATIO_LABELS)]
    fig.legend(handles=handles, loc="lower center", ncol=6, frameon=False, fontsize=9.5,
               title="Acres burned compared with the state's normal year", title_fontsize=10,
               bbox_to_anchor=(0.5, 0.06))
    fig.suptitle("2026: the model expected a disaster nearly everywhere. Reality was patchier.",
                 x=0.03, ha="left", fontsize=14, fontweight="semibold", y=0.99)
    fig.text(0.03, 0.935, "Model trained on 1993–2025 only and never shown 2026. "
             "Normal = the state's median year, 1993–2025.", color=MUTED, fontsize=10.5)
    fig.savefig(os.path.join(FIGS, "fig7_2026_reveal.png"))
    plt.close(fig)
    return d[["state", "forecast_ratio", "actual_ratio"]]


def main():
    os.makedirs(FIGS, exist_ok=True)
    t, timing, perims, states, cv, f26, metrics = load()
    fig_hook(t, perims, states)
    fig_trend(t)
    fig_season(timing)
    fig_map(perims, states)
    print(fig_states(t).round(2))
    fig_drivers(t)
    fig_skill(metrics)
    print(fig_reveal(f26, states).round(2))
    print("Saved figures to", os.path.abspath(FIGS))


if __name__ == "__main__":
    main()
