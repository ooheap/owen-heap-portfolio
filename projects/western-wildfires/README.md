# Can Winter Predict Fire Season?

Wildfire in the 11 Western US states, 1992–2026: how much burns, when the
season runs, what drives a bad year, and whether spring conditions can
forecast it. Write-up: `posts/western-wildfires.qmd`.

## Run it

```bash
pip install -r requirements.txt
python 01_pull_fires.py     # NIFC fire occurrence + perimeters  -> data/
python 02_pull_climate.py   # SNOTEL snowpack + NOAA climate     -> data/
python 03_season_table.py   # state-season table + season timing -> data/
python 04_forecast.py       # models, CV, 2026 holdout           -> data/, output/metrics.json
python 05_figures.py        # charts                             -> ../../assets/wildfire/
```

Each pull step caches to Parquet; delete a file in `data/` to re-pull it.

## Data sources (all public, no API key)

| Data | Source |
|---|---|
| Fire occurrence (discovery dates, state, size) | NIFC InFORM Fire Occurrence |
| Fire perimeters 1992–2024 | NIFC InterAgency Fire Perimeter History |
| Fire perimeters 2020–2026 | NIFC WFIGS Interagency Perimeters |
| April 1 snow water equivalent | USDA NRCS SNOTEL (AWDB REST API) |
| Statewide monthly max temp, precip, PDSI | NOAA NCEI nClimDiv |
| State boundaries | PublicaMundi us-states GeoJSON (Census-derived) |

## Key choices

- **Large fires only (1,000+ acres)**: tracked consistently over time and the bulk of burned area.
- **Burned area from merged outlines**: each year's perimeters are unioned before
  measuring, so duplicate records and complexes aren't double counted.
- **Snowpack as % of normal**: total SWE / total station medians, robust to stations
  joining and leaving the network.
- **2026 held out entirely** as a true out-of-sample test.
