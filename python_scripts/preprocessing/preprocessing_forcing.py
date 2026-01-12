# -*- coding: utf-8 -*-
"""
Project: KWO_Hydrobricks
Script : preprocessing_forcing.py

Purpose
-------
Create the forcing dataset for the temperature-index workflow by spatializing gridded precipitation
(RhiresD) and temperature (TabsD) to Hydro-Units, computing PET (Hamon), and exporting forcing to NetCDF.

Expected inputs (per catchment)
-------------------------------
data/<catchment>/working_dir/elevation_bands.csv
data/<catchment>/working_dir/unit_ids.tif

Expected inputs (shared dataset folders)
----------------------------------------
data/meteo/<METEO_REGION>/RhiresD_v2.0_swiss.lv95/*.nc
data/meteo/<METEO_REGION>/TabsD_v2.0_swiss.lv95/*.nc

Outputs
-------
data/<catchment>/working_dir/forcing.nc
"""

import netCDF4  # required by HydroBricks NetCDF readers
import os
from pathlib import Path
import hydrobricks as hb


# =============================================================================
# 1) USER SETTINGS (change only these in this block)
# =============================================================================
CATCHMENT_NAME = "ch_rhone"  # change catchment here 

# choose which meteo region folder to use (under data/meteo/)
METEO_REGION = "Meteo_Swiss_KWO_Region" # adapt if new catchment outside of KWO region is to preprocessed

DATA_CRS = 2056
DIM_X, DIM_Y = "E", "N"

RHIRES_GLOB = "RhiresD_ch01h.swiss.lv95_*.nc"
TABSD_GLOB  = "TabsD_ch01r.swiss.lv95_*.nc"


# =============================================================================
# 2) RELATIVE PATH SETUP (repo-safe)
# =============================================================================
if "__file__" in globals():
    SCRIPT_DIR = Path(__file__).resolve().parent
else:
    SCRIPT_DIR = Path(os.getcwd()).resolve()

PROJECT_DIR = SCRIPT_DIR.parent.parent  # ./KWO_Hydrobricks
DATA_DIR = PROJECT_DIR / "data"

CATCHMENT_DIR = DATA_DIR / CATCHMENT_NAME
WORKING_DIR = CATCHMENT_DIR / "working_dir"
WORKING_DIR.mkdir(parents=True, exist_ok=True)

# Inputs / Outputs
ELEV_BANDS_CSV = WORKING_DIR / "elevation_bands.csv"
UNIT_IDS_TIF   = WORKING_DIR / "unit_ids.tif"
FORCING_NC     = WORKING_DIR / "forcing.nc"

# --- CHANGED: MeteoSwiss data now lives under data/meteo/<METEO_REGION>/... ---
METEO_DIR  = DATA_DIR / "meteo" / METEO_REGION
RHIRES_DIR = METEO_DIR / "RhiresD_v2.0_swiss.lv95"
TABSD_DIR  = METEO_DIR / "TabsD_v2.0_swiss.lv95"


# =============================================================================
# 2.5) ABSOLUTE PATH SETUP (fallback if relative pathing fails)
# =============================================================================
USE_ABSOLUTE_PATHS = False

if USE_ABSOLUTE_PATHS:
    REPO_ROOT_ABS = Path(r"C:\PATH\TO\YOUR\KWO_Hydrobricks_REPO")

    DATA_DIR = REPO_ROOT_ABS / "data"
    CATCHMENT_DIR = DATA_DIR / CATCHMENT_NAME
    WORKING_DIR = CATCHMENT_DIR / "working_dir"
    WORKING_DIR.mkdir(parents=True, exist_ok=True)

    ELEV_BANDS_CSV = WORKING_DIR / "elevation_bands.csv"
    UNIT_IDS_TIF   = WORKING_DIR / "unit_ids.tif"
    FORCING_NC     = WORKING_DIR / "forcing.nc"

    METEO_DIR  = DATA_DIR / "meteo" / METEO_REGION
    RHIRES_DIR = METEO_DIR / "RhiresD_v2.0_swiss.lv95"
    TABSD_DIR  = METEO_DIR / "TabsD_v2.0_swiss.lv95"


# =============================================================================
# 3) SANITY CHECKS
# =============================================================================
for p in (ELEV_BANDS_CSV, UNIT_IDS_TIF, RHIRES_DIR, TABSD_DIR):
    if not Path(p).exists():
        raise FileNotFoundError(f"Missing: {p}")

if not any(RHIRES_DIR.glob(RHIRES_GLOB)):
    raise FileNotFoundError(f"No RhiresD matches {RHIRES_DIR / RHIRES_GLOB}")
if not any(TABSD_DIR.glob(TABSD_GLOB)):
    raise FileNotFoundError(f"No TabsD matches {TABSD_DIR / TABSD_GLOB}")

print(f"\n=== [02] Forcing preprocessing (temp-index): {CATCHMENT_NAME} ===")
print("Inputs:")
print(f" - {ELEV_BANDS_CSV}")
print(f" - {UNIT_IDS_TIF}")
print(f" - METEO_REGION = {METEO_REGION}")
print(f" - {RHIRES_DIR} ({RHIRES_GLOB})")
print(f" - {TABSD_DIR} ({TABSD_GLOB})")
print("Outputs:")
print(f" - {FORCING_NC}\n")


# =============================================================================
# 4) LOAD HU + BUILD FORCING
# =============================================================================
hu = hb.HydroUnits()
hu.load_from_csv(
    path=ELEV_BANDS_CSV,
    column_elevation="elevation",
    column_area="area",
    other_columns={"slope": "slope", "radiation": "radiation", "latitude": "latitude"},
)

forcing = hb.Forcing(hu)

forcing.spatialize_from_gridded_data(
    variable="precipitation",
    path=RHIRES_DIR,
    file_pattern=RHIRES_GLOB,
    data_crs=DATA_CRS,
    var_name="RhiresD",
    dim_x=DIM_X,
    dim_y=DIM_Y,
    raster_hydro_units=UNIT_IDS_TIF,
)

forcing.spatialize_from_gridded_data(
    variable="temperature",
    path=TABSD_DIR,
    file_pattern=TABSD_GLOB,
    data_crs=DATA_CRS,
    var_name="TabsD",
    dim_x=DIM_X,
    dim_y=DIM_Y,
    raster_hydro_units=UNIT_IDS_TIF,
)

forcing.compute_pet(method="Hamon", use=["t", "lat"])

forcing.save_as(str(FORCING_NC))
print(f"\n✅ Done. Forcing written to: {FORCING_NC}")
