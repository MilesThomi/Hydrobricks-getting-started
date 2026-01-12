# -*- coding: utf-8 -*-
"""
Project: KWO_Hydrobricks
Script : preprocessing_elevationbands.py

Purpose
-------
Preprocess catchment spatial inputs to create Hydro-Units (elevation bands) for the temperature-index
workflow, including potential radiation attributes and land-cover differentiation (ground vs. glacier).

Expected inputs (per catchment)
-------------------------------
data/<catchment>/outline.shp
data/<catchment>/dem.tif
data/<catchment>/glacier/<ice_outline_shp>      (required, default: sgi_2016_glacier.shp)
data/<catchment>/glacier/<debris_outline_shp>   (optional, default: sgi_2016_debris.shp)

Outputs
-------
data/<catchment>/working_dir/elevation_bands.csv
    - includes: elevation, area, slope, radiation
    - includes: latitude, longitude
    - includes: glacier_area, ground_area
data/<catchment>/working_dir/unit_ids.tif
data/<catchment>/working_dir/daily_potential_radiation.nc

How to switch catchment
-----------------------
Change CATCHMENT_NAME in Section 1.
"""

import os
from pathlib import Path
import numpy as np
import geopandas as gpd
from pyproj import Transformer
import rasterio
from rasterio import features
import pandas as pd
import hydrobricks as hb


# =============================================================================
# 1) USER SETTINGS (change only CATCHMENT_NAME this block)
# =============================================================================
CATCHMENT_NAME = "ch_rhone" # change catchment here 


# Glacier inputs (needed for land-cover columns)
GLACIER_ICE_SHP_NAME = "sgi_2016_glacier.shp"   # required
GLACIER_DEBRIS_SHP_NAME = "sgi_2016_debris.shp" # optional (can be missing)


RADIATION_RES_M = 25 # Radiation / discretization
ELEVATION_DISTANCE = 50  # [m] elevation band size (must match CH2018 workflow if you want consistency)


# =============================================================================
# 2) RELATIVE PATH SETUP
# =============================================================================
if "__file__" in globals():
    SCRIPT_DIR = Path(__file__).resolve().parent
else:
    SCRIPT_DIR = Path(os.getcwd()).resolve()

PROJECT_DIR = SCRIPT_DIR.parent.parent  # .../KWO_Hydrobricks
DATA_DIR = PROJECT_DIR / "data"

CATCHMENT_DIR = DATA_DIR / CATCHMENT_NAME
WORKING_DIR = CATCHMENT_DIR / "working_dir"
WORKING_DIR.mkdir(parents=True, exist_ok=True)

OUTLINE_SHP = CATCHMENT_DIR / "outline.shp"
DEM_TIF = CATCHMENT_DIR / "dem.tif"

GLACIER_DIR = CATCHMENT_DIR / "glacier"
GLACIER_ICE_SHP = GLACIER_DIR / GLACIER_ICE_SHP_NAME
GLACIER_DEBRIS_SHP = GLACIER_DIR / GLACIER_DEBRIS_SHP_NAME

# Outputs (ONLY renamed; logic unchanged)
ELEV_BANDS_CSV = WORKING_DIR / "elevation_bands.csv"
UNIT_IDS_TIF   = WORKING_DIR / "unit_ids.tif"
RADIATION_NC   = WORKING_DIR / "daily_potential_radiation.nc"

# =============================================================================
# 2.5) ABSOLUTE PATH SETUP (fallback if relative pathing fails)
# =============================================================================
# Set USE_ABSOLUTE_PATHS = True, then fill in REPO_ROOT_ABS or direct paths below.
USE_ABSOLUTE_PATHS = False

if USE_ABSOLUTE_PATHS:
    # 1) Point to your local clone of the repo (absolute)
    # Example (Windows): r"C:\Users\you\Documents\KWO_Hydrobricks"
    REPO_ROOT_ABS = Path(r"C:\PATH\TO\YOUR\KWO_Hydrobricks_REPO")

    # 2) Derived folders (do not change unless your repo layout differs)
    DATA_DIR = REPO_ROOT_ABS / "data"
    CATCHMENT_DIR = DATA_DIR / CATCHMENT_NAME
    WORKING_DIR = CATCHMENT_DIR / "working_dir"
    WORKING_DIR.mkdir(parents=True, exist_ok=True)

    # 3) Required inputs
    OUTLINE_SHP = CATCHMENT_DIR / "outline.shp"
    DEM_TIF = CATCHMENT_DIR / "dem.tif"

    GLACIER_DIR = CATCHMENT_DIR / "glacier"
    GLACIER_ICE_SHP = GLACIER_DIR / GLACIER_ICE_SHP_NAME
    GLACIER_DEBRIS_SHP = GLACIER_DIR / GLACIER_DEBRIS_SHP_NAME  # optional

    # 4) Outputs (you may change WORKING_DIR if you want outputs elsewhere)
    ELEV_BANDS_CSV = WORKING_DIR / "elevation_bands.csv"
    UNIT_IDS_TIF = WORKING_DIR / "unit_ids.tif"
    RADIATION_NC = WORKING_DIR / "daily_potential_radiation.nc"



# =============================================================================
# 3) SANITY CHECKS
# =============================================================================
for p in (CATCHMENT_DIR, OUTLINE_SHP, DEM_TIF):
    if not p.exists():
        raise FileNotFoundError(f"Missing: {p}")

if not GLACIER_ICE_SHP.exists():
    raise FileNotFoundError(
        f"Glacier outlines not found: {GLACIER_ICE_SHP}\n"
        f"Provide an ice polygon shapefile in {GLACIER_DIR}."
    )

print(f"\n=== [01] HU preprocessing (temp-index + land cover): {CATCHMENT_NAME} ===")
print("Outputs:")
print(f" - {ELEV_BANDS_CSV}")
print(f" - {UNIT_IDS_TIF}")
print(f" - {RADIATION_NC}\n")


# =============================================================================
# 4) COMPUTE RADIATION & DISCRETIZE (same API as original)
# =============================================================================
# Clean locked temporary if present (Windows)
tmp_down = WORKING_DIR / "downsampled_dem.tif"
try:
    if tmp_down.exists():
        tmp_down.unlink()
except Exception:
    pass  # don't crash if locked

catch = hb.Catchment(OUTLINE_SHP)
catch.extract_dem(DEM_TIF)
catch.calculate_slope_aspect()

catch.calculate_daily_potential_radiation(
    output_path=str(WORKING_DIR),
    resolution=RADIATION_RES_M,
    with_cast_shadows=False # activate for cast shadows to improve radiation-enhanced melt-system.
)

# Discretize by elevation + radiation
catch.discretize_by(
    criteria=["elevation", "radiation"],
    elevation_method="equal_intervals",
    elevation_distance=ELEVATION_DISTANCE,
)


# Save HU CSV & unit raster (original-style save functions)
catch.save_hydro_units_to_csv(ELEV_BANDS_CSV)
catch.save_unit_ids_raster(WORKING_DIR)

# Ensure unit_ids + radiation file names match your clean naming
default_unit_ids = WORKING_DIR / "unit_ids.tif"
if default_unit_ids.exists() and default_unit_ids != UNIT_IDS_TIF:
    default_unit_ids.replace(UNIT_IDS_TIF)

default_rad_nc = WORKING_DIR / "daily_potential_radiation.nc"
if default_rad_nc.exists() and default_rad_nc != RADIATION_NC:
    default_rad_nc.replace(RADIATION_NC)


# =============================================================================
# 5) ADD LAT/LON TO CSV WITHOUT BREAKING THE 2-ROW HEADER 
# =============================================================================
df2 = pd.read_csv(ELEV_BANDS_CSV, header=[0, 1])

# Compute catchment centroid once (same value for all HU rows, as in your original)
gdf = gpd.read_file(OUTLINE_SHP)
centroid = gdf.to_crs(2056).geometry.centroid.iloc[0]
lon, lat = Transformer.from_crs(2056, 4326, always_xy=True).transform(centroid.x, centroid.y)

df2[("latitude", "deg")] = lat
df2[("longitude", "deg")] = lon
df2.to_csv(ELEV_BANDS_CSV, index=False)

print("✓ Radiation & HU saved (incl. slope, radiation, latitude, longitude).")


# =============================================================================
# 6) LAND-COVER ADDITION: glacier vs. ground per HU
# =============================================================================
# Rasterize glacier polygons on the same grid as unit_ids.tif
with rasterio.open(UNIT_IDS_TIF) as src:
    unit_ids = src.read(1)
    transform = src.transform
    crs = src.crs
    height, width = src.height, src.width

# Load glacier polygons (reproject to unit_ids CRS)
ice_gdf = gpd.read_file(GLACIER_ICE_SHP)
if ice_gdf.empty:
    raise ValueError(f"No geometries in glacier shapefile: {GLACIER_ICE_SHP}")
ice_gdf = ice_gdf.to_crs(crs)

# Optional debris polygons – add to glacier where present
glacier_shapes = [(geom, 1) for geom in ice_gdf.geometry if not geom.is_empty]

if GLACIER_DEBRIS_SHP.exists():
    debris_gdf = gpd.read_file(GLACIER_DEBRIS_SHP)
    if not debris_gdf.empty:
        debris_gdf = debris_gdf.to_crs(crs)
        glacier_shapes += [(geom, 1) for geom in debris_gdf.geometry if not geom.is_empty]

# Rasterize: glacier mask (1 inside glacier or debris, 0 elsewhere)
glacier_raster = features.rasterize(
    glacier_shapes,
    out_shape=(height, width),
    transform=transform,
    fill=0,
    dtype='uint8'
)

# Compute per-unit glacier fractions
unique_ids = np.unique(unit_ids)
unique_ids = unique_ids[unique_ids > 0]

glacier_fraction_by_id = {}
for uid in unique_ids:
    mask = (unit_ids == uid)
    total_pix = int(mask.sum())
    if total_pix == 0:
        glacier_fraction_by_id[uid] = 0.0
        continue
    glacier_pix = int((mask & (glacier_raster == 1)).sum())
    glacier_fraction_by_id[uid] = glacier_pix / total_pix


# ── Append glacier_area & ground_area to CSV (match 'area' units) ─────────────
bands = pd.read_csv(ELEV_BANDS_CSV, header=[0, 1])

def _find_column(df_, name_lower):
    for col in df_.columns:
        if str(col[0]).strip().lower() == name_lower:
            return col
    return None

# Try to find ID column
id_col = None
for candidate in ('unit_id', 'id'):
    id_col = _find_column(bands, candidate)
    if id_col is not None:
        break

# Find area column
area_col = _find_column(bands, 'area')
if area_col is None:
    # Fallback: one-row header
    bands1 = pd.read_csv(ELEV_BANDS_CSV)
    if 'area' not in [str(c).strip().lower() for c in bands1.columns]:
        raise KeyError("Could not find 'area' column in elevation_bands.csv.")
    raise KeyError("CSV header structure differs (expected 2-row header).")

# Decide unit ids per row
if id_col is None:
    # assume rows are sorted by unit id ascending
    ids_in_rows = unique_ids
    if len(ids_in_rows) != len(bands):
        raise ValueError(
            "No unit id column found and row count does not match number of unit ids.\n"
            "Add an id column or adjust mapping logic."
        )
else:
    ids_in_rows = [int(x) for x in bands[id_col].values]

area_vals = bands[area_col].values
gl_area = []
gr_area = []
for uid, a in zip(ids_in_rows, area_vals):
    frac = glacier_fraction_by_id.get(int(uid), 0.0)
    g = a * frac
    gl_area.append(g)
    gr_area.append(a - g)

area_unit = area_col[1]
bands[("glacier_area", area_unit)] = gl_area
bands[("ground_area", area_unit)] = gr_area
bands.to_csv(ELEV_BANDS_CSV, index=False)

print("✓ Land-cover columns appended: glacier_area, ground_area")
print("=== [01] Done ===\n")
