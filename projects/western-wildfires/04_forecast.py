"""
Stage 4: Can we forecast a state's fire season?

Target: log10(acres burned + 1) for each state and year. Logs are used
because fire seasons vary by orders of magnitude; the model is judged on
getting the *size class* right, not on matching a single mega-fire.

Three models of increasing information:

  baseline  - "climatology": each state's own typical year plus the long-run
              trend. Everything else has to beat this to be worth anything.
  spring    - baseline + what is known by June 1: April snowpack, spring heat,
              winter precipitation, May drought index, last year's fires.
              This is a real forecast.
  hindsight - spring + the summer's actual temperature. Not a forecast (you
              cannot know summer heat in May), but it shows how much skill a
              perfect seasonal temperature outlook would add.

Validation: leave-one-year-out. For each year 1992-2025, fit on every other
year and predict all 11 states for the held-out year. 2026 is never used for
training - it is the final, true out-of-sample test.
"""

import json
import os

import numpy as np
import pandas as pd
from sklearn.linear_model import RidgeCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
OUT = os.path.join(HERE, "output")
TEST_YEAR = 2026

BASE = ["year"]
SPRING = BASE + ["snow_pct_normal", "spring_tmax_anom", "winter_pcpn_pct",
                 "may_pdsi", "prev_log_acres"]
HINDSIGHT = SPRING + ["summer_tmax_anom"]
MODELS = {"baseline": BASE, "spring": SPRING, "hindsight": HINDSIGHT}


def prepare(t: pd.DataFrame) -> pd.DataFrame:
    t = t[t["year"] >= 1993].copy()  # 1993+ so every row has last year's fires
    # Arizona/New Mexico have only a handful of snow sites; cap extreme % values.
    t["snow_pct_normal"] = t["snow_pct_normal"].clip(0, 250)
    return t


def design(df: pd.DataFrame, feats: list[str]) -> pd.DataFrame:
    """Features + one indicator per state (each state gets its own baseline)."""
    states = pd.get_dummies(df["state"], prefix="st", dtype=float)
    return pd.concat([df[feats], states], axis=1)


def model():
    return make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(-2, 3, 30)))


def loyo(df: pd.DataFrame, feats: list[str]) -> pd.Series:
    preds = pd.Series(index=df.index, dtype=float)
    X, y = design(df, feats), df["log_acres"]
    for yr in sorted(df["year"].unique()):
        test = df["year"] == yr
        m = model().fit(X[~test], y[~test])
        preds[test] = m.predict(X[test])
    return preds


def r2(y, p):
    return 1 - ((y - p) ** 2).sum() / ((y - y.mean()) ** 2).sum()


def main():
    os.makedirs(OUT, exist_ok=True)
    t = prepare(pd.read_parquet(os.path.join(DATA, "state_season.parquet")))
    train = t[t["year"] < TEST_YEAR].copy()
    test = t[t["year"] == TEST_YEAR].copy()

    metrics = {}
    for name, feats in MODELS.items():
        train[f"pred_{name}"] = loyo(train, feats)
        y, p = train["log_acres"], train[f"pred_{name}"]
        # "Big year" call: is this state-season in the top third for that state?
        big = y > train.groupby("state")["log_acres"].transform(lambda s: s.quantile(2 / 3))
        call = p > train.groupby("state")[f"pred_{name}"].transform(lambda s: s.quantile(2 / 3))
        metrics[name] = {
            "cv_r2": round(r2(y, p), 3),
            "cv_mae_log10": round((y - p).abs().mean(), 3),
            "big_year_hit_rate": round((call & big).sum() / big.sum(), 3),
        }

    # Fit on all training years, predict the held-out 2026 season.
    coefs = {}
    for name, feats in MODELS.items():
        m = model().fit(design(train, feats), train["log_acres"])
        test[f"pred_{name}"] = m.predict(design(test, feats))
        ridge = m[-1]
        coefs[name] = dict(zip(design(train, feats).columns,
                               np.round(ridge.coef_, 3)))  # per 1 SD of each feature

    for name in MODELS:
        metrics[name]["test_2026_mae_log10"] = round(
            (test["log_acres"] - test[f"pred_{name}"]).abs().mean(), 3)
        metrics[name]["test_2026_west_acres_pred"] = round(
            float((10 ** test[f"pred_{name}"]).sum()))
    metrics["test_2026_west_acres_actual"] = round(float(test["acres_burned"].sum()))

    # Each state's "normal" (median of its training years) for the reveal maps.
    normal = train.groupby("state")["log_acres"].median().rename("normal_log_acres")
    test = test.join(normal, on="state")

    train.to_parquet(os.path.join(DATA, "cv_predictions.parquet"), index=False)
    test.to_parquet(os.path.join(DATA, "forecast_2026.parquet"), index=False)
    with open(os.path.join(OUT, "metrics.json"), "w") as f:
        json.dump({"metrics": metrics, "standardized_coefficients": coefs}, f, indent=2)

    print(json.dumps(metrics, indent=2))
    print(json.dumps(coefs["spring"], indent=1))
    cols = ["state", "acres_burned", "pred_spring", "pred_hindsight", "normal_log_acres"]
    view = test[cols].copy()
    for c in ["pred_spring", "pred_hindsight", "normal_log_acres"]:
        view[c] = (10 ** view[c]).round(-3)
    print(view.round(-3).to_string(index=False))


if __name__ == "__main__":
    main()
