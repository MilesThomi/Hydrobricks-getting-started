# -*- coding: utf-8 -*-
"""
Project: KWO_Hydrobricks
Script : export_discharge_csv_wholeperiod.py

Purpose
-------
Create discharge CSV exports (no discharge observations required).
The script runs the Socont temperature-index configuration using a provided parameter set and forcing,
then exports:
1) Daily simulated discharge (mm/day and m³/s) after warm-up
2) Monthly climatology (12 rows: calendar-month mean across the full post-warmup period) in mm/day and m³/s

Expected inputs (per catchment)
-------------------------------
data/<catchment>/working_dir/elevation_bands.csv
    - must include: elevation, ground_area, glacier_area
data/<catchment>/working_dir/unit_ids.tif
data/<catchment>/working_dir/forcing.nc
    - must contain variables: p, t and time dimension
data/<catchment>/working_dir/daily_potential_radiation.nc
data/<catchment>/outline.shp
parameter_sets/<parameter_file>.txt
    - or an absolute parameter file path

Outputs
-------
data/<catchment>/working_dir/discharge_sim_daily_<catchment>_<timestamp>.csv
data/<catchment>/working_dir/discharge_sim_monthlyclim_<catchment>_<timestamp>.csv

How to switch catchment
-----------------------
Change CATCHMENT_NAME in Section 1.
"""

import netCDF4

from pathlib import Path
from datetime import datetime
import os

import numpy as np
import pandas as pd
import xarray as xr
import geopandas as gpd

import hydrobricks as hb
import hydrobricks.models as models


# =============================================================================
# 1) CONFIG (change only this block)
# =============================================================================
CATCHMENT_NAME = "ch_rhone"  # change catchment here
WARMUP_DAYS = 365

# If outline area computation fails (CRS issues), set manually (km²). Otherwise keep None.
AREA_KM2_OVERRIDE = None  # e.g. 39.4

# Parameter file
# --- option A (repo-local, recommended) ---
PARAMETER_FILE = Path("parameter_sets") / "parameters_ch_trift_stein_wenden_Reference_1.txt"
# --- option B (external) ---
# PARAMETER_FILE = Path(r"C:\KWO_Hydrobricks\parameter_sets_and_results\parameters_xxx.txt")


# =============================================================================
# 2) REPO-SAFE PATHS (robust)
# =============================================================================
def find_repo_root(start: Path) -> Path:
    """Walk upwards until we find a folder containing both 'data/' and 'python_scripts/'."""
    start = start.resolve()
    for p in [start] + list(start.parents):
        if (p / "data").exists() and (p / "python_scripts").exists():
            return p
    raise RuntimeError(
        "Could not locate repo root. Expected a folder containing both 'data/' and 'python_scripts/'. "
        "Enable USE_ABSOLUTE_PATHS in Section 2.5 if needed."
    )

if "__file__" in globals():
    SCRIPT_DIR = Path(__file__).resolve().parent
else:
    SCRIPT_DIR = Path(os.getcwd()).resolve()

PROJECT_ROOT = find_repo_root(SCRIPT_DIR)

DATA_DIR = PROJECT_ROOT / "data"
CATCH_DIR = DATA_DIR / CATCHMENT_NAME
WORKING_DIR = CATCH_DIR / "working_dir"
WORKING_DIR.mkdir(parents=True, exist_ok=True)

ELEV_BANDS_CSV = WORKING_DIR / "elevation_bands.csv"
UNIT_IDS_TIF = WORKING_DIR / "unit_ids.tif"
FORCING_NC = WORKING_DIR / "forcing.nc"
RADIATION_NC = WORKING_DIR / "daily_potential_radiation.nc"
OUTLINE_SHP = CATCH_DIR / "outline.shp"

PARAMETER_FILE = (PROJECT_ROOT / PARAMETER_FILE) if not PARAMETER_FILE.is_absolute() else PARAMETER_FILE


# =============================================================================
# 2.5) ABSOLUTE PATH SETUP (fallback)
# =============================================================================
USE_ABSOLUTE_PATHS = False

if USE_ABSOLUTE_PATHS:
    REPO_ROOT_ABS = Path(r"C:\PATH\TO\YOUR\KWO_Hydrobricks_REPO")

    PROJECT_ROOT = REPO_ROOT_ABS
    DATA_DIR = PROJECT_ROOT / "data"
    CATCH_DIR = DATA_DIR / CATCHMENT_NAME
    WORKING_DIR = CATCH_DIR / "working_dir"
    WORKING_DIR.mkdir(parents=True, exist_ok=True)

    ELEV_BANDS_CSV = WORKING_DIR / "elevation_bands.csv"
    UNIT_IDS_TIF = WORKING_DIR / "unit_ids.tif"
    FORCING_NC = WORKING_DIR / "forcing.nc"
    RADIATION_NC = WORKING_DIR / "daily_potential_radiation.nc"
    OUTLINE_SHP = CATCH_DIR / "outline.shp"

    PARAMETER_FILE = Path(r"C:\PATH\TO\parameter_sets\parameters_xxx.txt")


# =============================================================================
# 3) INPUT CHECKS
# =============================================================================
required = [ELEV_BANDS_CSV, UNIT_IDS_TIF, FORCING_NC, RADIATION_NC, OUTLINE_SHP, PARAMETER_FILE]
for p in required:
    if not p.exists():
        raise FileNotFoundError(f"Missing required file: {p}")


# =============================================================================
# 4) CATCHMENT AREA (km²) -> conversion mm/day -> m³/s
# =============================================================================
def get_area_km2(outline_shp: Path, override_km2: float | None) -> float:
    if override_km2 is not None:
        return float(override_km2)

    gdf = gpd.read_file(outline_shp)
    if gdf.empty:
        raise ValueError(f"Outline file is empty: {outline_shp}")

    # Ensure projected CRS for area (prefer EPSG:2056)
    if gdf.crs is None:
        # If missing CRS, we cannot reliably compute area
        raise ValueError(
            f"Outline has no CRS: {outline_shp}. "
            "Set AREA_KM2_OVERRIDE in config."
        )

    if gdf.crs.is_geographic:
        gdf = gdf.to_crs(2056)
    else:
        # still convert to 2056 for consistency if possible
        try:
            gdf = gdf.to_crs(2056)
        except Exception:
            pass

    area_m2 = float(gdf.geometry.area.sum())
    return area_m2 / 1e6

AREA_KM2 = get_area_km2(OUTLINE_SHP, AREA_KM2_OVERRIDE)

# mm/day -> m³/s: (mm/day * 1e-3 m/mm * Area_m2) / 86400 s/day
MM_DAY_TO_M3_S = (AREA_KM2 * 1e6 * 1e-3) / 86400.0  # = AREA_KM2 * 1000 / 86400


# =============================================================================
# 5) HYDRO-UNITS
# =============================================================================
land_cover_types = ["ground", "glacier"]
land_cover_names = ["ground", "glacier"]

_cols = pd.read_csv(ELEV_BANDS_CSV, nrows=1).columns.map(str)
need = {"ground_area", "glacier_area"}
if not need.issubset({c.strip().lower() for c in _cols}):
    raise KeyError("elevation_bands.csv must include 'ground_area' and 'glacier_area' columns.")

hydro_units = hb.HydroUnits(land_cover_types, land_cover_names)
hydro_units.load_from_csv(
    path=ELEV_BANDS_CSV,
    column_elevation="elevation",
    columns_areas={"ground": "ground_area", "glacier": "glacier_area"},
    other_columns={"slope": "slope", "radiation": "radiation"},
)


# =============================================================================
# 6) FORCING + RADIATION MAPPING
# =============================================================================
forcing = hb.Forcing(hydro_units)
forcing.load_from(str(FORCING_NC))

catchment = hb.Catchment(OUTLINE_SHP)
catchment.load_unit_ids_from_raster(WORKING_DIR, UNIT_IDS_TIF.name)

forcing.spatialize_from_gridded_data(
    variable="solar_radiation",
    var_name="radiation",
    path=RADIATION_NC.parent,
    file_pattern=RADIATION_NC.name,
    data_crs=2056,
    dim_x="x",
    dim_y="y",
    raster_hydro_units=UNIT_IDS_TIF,
)


# =============================================================================
# 7) TIME WINDOW = full forcing period
# =============================================================================
ds_forc = xr.open_dataset(FORCING_NC)
t_forc = pd.to_datetime(ds_forc["time"].values)
RUN_START, RUN_END = t_forc.min(), t_forc.max()

if len(t_forc) <= WARMUP_DAYS + 10:
    raise ValueError(
        f"Forcing period too short ({len(t_forc)} days) for WARMUP_DAYS={WARMUP_DAYS}. "
        "Reduce warm-up or provide longer forcing."
    )


# =============================================================================
# 8) MODEL FACTORY
# =============================================================================
def build_model(start: pd.Timestamp, end: pd.Timestamp, record_all: bool = False):
    m = models.Socont(
        soil_storage_nb=2,
        surface_runoff="linear_storage",
        snow_melt_process="melt:temperature_index",
        land_cover_types=land_cover_types,
        land_cover_names=land_cover_names,
        record_all=record_all,
    )
    m.setup(
        spatial_structure=hydro_units,
        output_path=str(WORKING_DIR),
        start_date=start.strftime("%Y-%m-%d"),
        end_date=end.strftime("%Y-%m-%d"),
    )
    return m


# =============================================================================
# 9) PARAMETERS: discover + load values from file
# =============================================================================
_param_model = build_model(RUN_START, RUN_END, record_all=False)
parameters = _param_model.generate_parameters()

# Optional data parameters (only if model doesn't already provide them)
existing_names = set(parameters.parameters["name"].astype(str))
if "precip_corr_factor" not in existing_names:
    parameters.add_data_parameter("precip_corr_factor", 1.0, min_value=0.7, max_value=1.3)
if "precip_gradient" not in existing_names:
    parameters.add_data_parameter("precip_gradient", 0.0, min_value=0.0, max_value=0.2)

# Accept only these keys from the parameter file
parameters.allow_changing = [
    "melt_factor",
    "r_snow",
    "melt_t_snow",
    "r_ice",
    "melt_t_ice",
    "k_snow",
    "k_ice",
    "A",
    "k_slow_1",
    "k_slow_2",
    "percol",
    "k_quick",
    "precip_corr_factor",
    "precip_gradient",
]

valid_keys = set(parameters.allow_changing)
best_params = {}

with open(PARAMETER_FILE, "r", encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if (not line) or line.startswith("#") or ("=" not in line):
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        if key not in valid_keys:
            continue
        try:
            best_params[key] = float(val)
        except ValueError:
            continue

parameters.set_values(best_params, check_range=False)


# =============================================================================
# 10) RUN MODEL
# =============================================================================
m = build_model(RUN_START, RUN_END, record_all=False)
m.run(parameters=parameters, forcing=forcing)

sim_mmday = np.asarray(m.get_outlet_discharge(), dtype=float)  # mm/day
sim_series = pd.Series(sim_mmday, index=t_forc)

# Warm-up trimming (everything exported is post-warmup)
sim_post = sim_series.iloc[WARMUP_DAYS:]
time_post = sim_post.index

sim_post_m3s = sim_post * MM_DAY_TO_M3_S


# =============================================================================
# 11) EXPORT CSVs
# =============================================================================
run_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
daily_csv = WORKING_DIR / f"discharge_sim_daily_{CATCHMENT_NAME}_{run_timestamp}.csv"
monthly_csv = WORKING_DIR / f"discharge_sim_monthlyclim_{CATCHMENT_NAME}_{run_timestamp}.csv"

# 1) Daily discharge CSV (post-warmup)
df_daily = pd.DataFrame(
    {
        "date": time_post.strftime("%Y-%m-%d"),
        "q_sim_mmday": sim_post.values,
        "q_sim_m3s": sim_post_m3s.values,
    }
)
df_daily.to_csv(daily_csv, index=False)

# 2) Monthly climatology (12 rows; calendar-month mean over post-warmup period)
df_tmp = pd.DataFrame({"q_mmday": sim_post.values, "q_m3s": sim_post_m3s.values}, index=time_post)
clim = df_tmp.groupby(df_tmp.index.month).mean().reindex(range(1, 13))

df_monthly = pd.DataFrame(
    {
        "month": np.arange(1, 13),
        "month_name": ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"],
        "q_sim_mmday_mean": clim["q_mmday"].values,
        "q_sim_m3s_mean": clim["q_m3s"].values,
    }
)

# Helpful metadata columns (repeat in each row for clarity)
df_monthly["area_km2"] = AREA_KM2
df_monthly["warmup_days"] = WARMUP_DAYS
df_monthly["period_start_post_warmup"] = time_post.min().strftime("%Y-%m-%d")
df_monthly["period_end_post_warmup"] = time_post.max().strftime("%Y-%m-%d")

df_monthly.to_csv(monthly_csv, index=False)

print("\n============================================================")
print("CSV export complete (whole period, post-warmup)")
print("============================================================")
print(f"Catchment                : {CATCHMENT_NAME}")
print(f"Forcing period           : {RUN_START.date()} → {RUN_END.date()}")
print(f"Export period (post-WU)  : {time_post.min().date()} → {time_post.max().date()}")
print(f"Warm-up days             : {WARMUP_DAYS}")
print(f"Catchment area (km²)     : {AREA_KM2:.4f}")
print(f"Conversion factor        : 1 mm/day = {MM_DAY_TO_M3_S:.6f} m³/s")
print(f"Daily CSV                : {daily_csv}")
print(f"Monthly climatology CSV  : {monthly_csv}")
print("============================================================\n")
