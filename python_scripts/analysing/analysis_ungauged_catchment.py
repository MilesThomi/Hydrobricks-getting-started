# -*- coding: utf-8 -*-
"""
Project: KWO_Hydrobricks
Script : analysis_ungauged_catchment.py

Purpose
-------
Run a HydroBricks Socont temperature-index configuration with land-cover differentiation (ground/glacier)
and HU-mapped radiation forcing for catchments WITHOUT discharge observations. The workflow runs a single
continuous simulation over the full forcing period, applies warm-up, produces diagnostic plots, and writes
a results NetCDF.

Expected inputs (per catchment)
-------------------------------
data/<catchment>/working_dir/elevation_bands.csv
    - must include: elevation, ground_area, glacier_area
    - should include: slope, radiation
data/<catchment>/working_dir/unit_ids.tif
data/<catchment>/working_dir/forcing.nc
    - must contain variables: p, t and time dimension
data/<catchment>/working_dir/daily_potential_radiation.nc
data/<catchment>/outline.shp
parameter_sets/<parameter_file>.txt
    - or an absolute parameter file path (see config in Section 1)

Outputs
-------
1) NetCDF (simulation results):
   data/<catchment>/working_dir/results_noobs_<catchment>_<timestamp>.nc

2) Console report:
   - forcing time window
   - water balance summary (after warm-up)

3) Plots (shown; not saved by default):
   - hydrograph (Qsim + precip + temp) after warm-up
   - monthly mean discharge time series (after warm-up)
   - monthly mean with % difference vs its long-term mean (optional sanity check)
   - regime plot (calendar-month mean discharge)
   - aggregate water balance bar (precip vs sim discharge; mm)
   - FDC of simulated discharge (after warm-up)

How to switch catchment
-----------------------
Change CATCHMENT_NAME in Section 1.
"""

import netCDF4 
from pathlib import Path
from datetime import datetime
import shutil

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import xarray as xr

import hydrobricks as hb
import hydrobricks.models as models



# =============================================================================
# 1) CONFIG (change only this block)
# =============================================================================
CATCHMENT_NAME = "ch_rhone"  # change catchment here 
WARMUP_DAYS = 365


# --- option A (repo-local) ---
PARAMETER_FILE = Path("parameter_sets") / "parameters_ch_trift_stein_wenden_Reference_2.txt"

# --- option B (external) ---
# PARAMETER_FILE = Path(r"C:\PATH\TO\parameter_sets_and_results\parameters_xxx.txt")


# =============================================================================
# 2) REPO-SAFE PATHS
# =============================================================================
try:
    SCRIPT_DIR = Path(__file__).resolve().parent
except NameError:
    SCRIPT_DIR = Path.cwd().resolve()

PROJECT_ROOT = SCRIPT_DIR.parent.parent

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

run_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
RESULTS_NC = WORKING_DIR / f"results_noobs_{CATCHMENT_NAME}_{run_timestamp}.nc"


# =============================================================================
# 2.5) ABSOLUTE PATH SETUP (fallback if relative pathing fails)
# =============================================================================
USE_ABSOLUTE_PATHS = False

if USE_ABSOLUTE_PATHS:
    REPO_ROOT_ABS = Path(r"C:\PATH\TO\YOUR\KWO_Hydrobricks_REPO")

    DATA_DIR = REPO_ROOT_ABS / "data"
    CATCH_DIR = DATA_DIR / CATCHMENT_NAME
    WORKING_DIR = CATCH_DIR / "working_dir"
    WORKING_DIR.mkdir(parents=True, exist_ok=True)

    ELEV_BANDS_CSV = WORKING_DIR / "elevation_bands.csv"
    UNIT_IDS_TIF   = WORKING_DIR / "unit_ids.tif"
    FORCING_NC     = WORKING_DIR / "forcing.nc"
    RADIATION_NC   = WORKING_DIR / "daily_potential_radiation.nc"
    OUTLINE_SHP    = CATCH_DIR / "outline.shp"

    PARAMETER_FILE = Path(r"C:\PATH\TO\parameter_sets\parameters_xxx.txt")

    run_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    RESULTS_NC = WORKING_DIR / f"results_noobs_{CATCHMENT_NAME}_{run_timestamp}.nc"


# =============================================================================
# PLOTTING BEHAVIOUR (Spyder-friendly)
# =============================================================================
SHOW_PLOTS = True
CLOSE_FIGURES = False

if SHOW_PLOTS:
    plt.ion()


def _show_and_maybe_close(fig=None):
    if SHOW_PLOTS:
        plt.show()
        plt.pause(0.001)
    if CLOSE_FIGURES:
        if fig is None:
            plt.close("all")
        else:
            plt.close(fig)


# Plot styling conventions
LW_Q = 1.2
LW_TEMP = 1.2
MS_Q = 4

SIM_COLOR = "tab:blue"
SIM_LS = "--"
TEMP_COLOR = "orange"



# =============================================================================
# 3) INPUT CHECKS
# =============================================================================
required = [ELEV_BANDS_CSV, UNIT_IDS_TIF, FORCING_NC, RADIATION_NC, OUTLINE_SHP, PARAMETER_FILE]
for p in required:
    if not p.exists():
        raise FileNotFoundError(f"Missing required file: {p}")


# =============================================================================
# 4) HYDRO-UNITS (2 land covers: ground + glacier)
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
# 5) FORCING
# =============================================================================
forcing = hb.Forcing(hydro_units)
forcing.load_from(str(FORCING_NC))


# =============================================================================
# 6) RADIATION MAPPING (gridded potential radiation -> HU forcing variable)
# =============================================================================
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
# 7) TIME WINDOW: full forcing period
# =============================================================================
ds_forc = xr.open_dataset(FORCING_NC)
t_forc = pd.to_datetime(ds_forc["time"].values)
RUN_START, RUN_END = t_forc.min(), t_forc.max()

print("\n============================================================")
print("HydroBricks analysis (NO OBS) — WHOLE PERIOD")
print("============================================================")
print(f"Catchment : {CATCHMENT_NAME}")
print(f"Repo root : {PROJECT_ROOT}")
print(f"Working   : {WORKING_DIR}")
print(f"Forcing   : {RUN_START.date()} → {RUN_END.date()}")
print(f"Warm-up   : {WARMUP_DAYS} days (applied to plots + water balance + FDC)")
print(f"Params    : {PARAMETER_FILE}")
print(f"NetCDF out: {RESULTS_NC}")
print("============================================================\n")

if len(t_forc) <= WARMUP_DAYS + 10:
    raise ValueError(
        f"Forcing period too short ({len(t_forc)} days) for WARMUP_DAYS={WARMUP_DAYS}. "
        "Reduce warm-up or provide longer forcing."
    )


# =============================================================================
# 8) MODEL FACTORY
# =============================================================================
def build_model(start, end, record_all=False):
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

# Fill starting values with midpoints
dfp = parameters.parameters.copy()
num_min = pd.to_numeric(dfp["min"], errors="coerce")
num_max = pd.to_numeric(dfp["max"], errors="coerce")
with np.errstate(invalid="ignore"):
    dfp.loc[:, "value"] = np.where(
        np.isfinite(num_min + num_max),
        (num_min + num_max) / 2.0,
        dfp.get("value", np.nan),
    )
parameters.parameters = dfp

# Allow list (used only to filter what we accept from the parameter file)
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

print("[Parameters] Loaded from file:")
for k in parameters.allow_changing:
    if k in best_params:
        print(f"  {k} = {best_params[k]:.6f}")


# =============================================================================
# 10) RUN + SAVE NETCDF COPY
# =============================================================================
m = build_model(RUN_START, RUN_END, record_all=True)
m.run(parameters=parameters, forcing=forcing)

m.dump_outputs(str(WORKING_DIR))
src_nc = WORKING_DIR / "results.nc"
shutil.copy(src_nc, RESULTS_NC)
print(f"\n[NetCDF] Outputs saved to: {RESULTS_NC}")

sim_full = m.get_outlet_discharge()  # mm/day
sim_series = pd.Series(sim_full, index=t_forc)

# Warm-up trimming (sim only)
sim_trim = sim_series.iloc[WARMUP_DAYS:]
t_trim = sim_trim.index


# =============================================================================
# 11) FORCING SERIES (catchment-mean P and T, aligned to forcing time)
# =============================================================================
precip_mean = ds_forc["p"].mean(dim="hydro_units").values
temp_mean = ds_forc["t"].mean(dim="hydro_units").values

precip_series = pd.Series(precip_mean, index=t_forc)
temp_series = pd.Series(temp_mean, index=t_forc)

precip_trim = precip_series.iloc[WARMUP_DAYS:]
temp_trim = temp_series.iloc[WARMUP_DAYS:]


# =============================================================================
# 12) WATER BALANCE (after warm-up)
# =============================================================================
total_precip = precip_trim.sum()
total_sim = sim_trim.sum()

print("\n=== Water Balance After Warm-up (FORCING window) ===")
print(f"Total precipitation input: {total_precip:.1f} mm")
print(f"Total simulated discharge: {total_sim:.1f} mm")

fig, ax = plt.subplots(figsize=(6, 4))
labels = ["Precipitation", "Sim discharge"]
values = [total_precip, total_sim]
ax.bar(labels, values)
ax.set_ylabel("Total [mm]")
ax.set_title("Aggregate Water Balance After Warm-up")
for i, v in enumerate(values):
    ax.text(i, v * 1.02, f"{v:.0f}", ha="center")
ax.grid(True, which="both", linestyle=":")
plt.tight_layout()
_show_and_maybe_close(fig)


# =============================================================================
# 13) PLOTS (after warm-up; shown; not saved)
# =============================================================================
def plot_hydrograph_sim(sim_s, precip_vals, temp_vals, title):
    fig, ax1 = plt.subplots(figsize=(12, 6))

    ax1.plot(
        sim_s.index, sim_s.values,
        color=SIM_COLOR, linestyle=SIM_LS, linewidth=LW_Q,
        label="Simulated discharge"
    )
    ax1.set_ylabel("Discharge [mm/day]")
    ax1.set_xlabel("Time")
    ax1.tick_params(axis="x", rotation=45)
    ax1.grid(True, linestyle="dotted")

    ax2 = ax1.twinx()
    bars = ax2.bar(
        sim_s.index, -precip_vals,
        width=1, alpha=0.3,
        label="Precipitation"
    )
    ax2.set_ylabel("Precipitation [mm/day]")
    ax2.set_ylim(bottom=-np.max(precip_vals), top=0)

    ax3 = ax1.twinx()
    ax3.spines["right"].set_position(("axes", 1.1))
    ax3.plot(
        sim_s.index, temp_vals,
        color=TEMP_COLOR, linewidth=LW_TEMP,
        label="Temperature"
    )
    ax3.set_ylabel("Temperature [°C]")

    handles = [ax1.lines[0], bars, ax3.lines[0]]
    labels = [h.get_label() for h in handles]
    ax1.legend(handles, labels, loc="upper left")

    plt.title(title)
    plt.tight_layout()
    _show_and_maybe_close(fig)

plot_hydrograph_sim(
    sim_trim,
    precip_trim.values,
    temp_trim.values,
    f"{CATCHMENT_NAME} – Simulated discharge (after warm-up)"
)

# Monthly mean time series (after warm-up)
monthly_sim = sim_trim.resample("ME").mean()

fig, ax = plt.subplots(figsize=(12, 4.5))
ax.plot(
    monthly_sim.index, monthly_sim.values,
    color=SIM_COLOR, linestyle=SIM_LS, linewidth=LW_Q,
    marker="o", markersize=MS_Q,
    label="Simulated discharge"
)
ax.set_title("Monthly mean simulated discharge (after warm-up)")
ax.set_ylabel("Mean discharge [mm/day]")
ax.set_xlabel("Month")
ax.grid(True, linestyle=":")
ax.legend()
plt.tight_layout()
_show_and_maybe_close(fig)

# Regime plot (calendar-month means)
reg_sim = sim_trim.groupby(sim_trim.index.month).mean().reindex(np.arange(1, 13))
months = np.arange(12)
month_labels = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]

fig, ax = plt.subplots(figsize=(9, 4.5))
ax.plot(
    months, reg_sim.values,
    color=SIM_COLOR, linestyle=SIM_LS, linewidth=LW_Q,
    marker="o", markersize=MS_Q,
    label="Simulated"
)
ax.set_xticks(months)
ax.set_xticklabels(month_labels)
ax.set_xlabel("Calendar month")
ax.set_ylabel("Mean discharge [mm/day]")
ax.set_title("Mean monthly discharge regime (after warm-up)")
ax.grid(True, linestyle=":")
ax.legend()
plt.tight_layout()
_show_and_maybe_close(fig)

# FDC (sim only, after warm-up)
def plot_fdc_sim(sim_arr, title):
    sim_sorted = np.sort(sim_arr)[::-1]
    p = np.arange(1, len(sim_arr) + 1) / len(sim_arr) * 100

    fig = plt.figure(figsize=(6, 4))
    plt.plot(p, sim_sorted, color=SIM_COLOR, linestyle=SIM_LS, linewidth=LW_Q, label="Simulated discharge")
    plt.xlabel("Exceedance probability [%]")
    plt.ylabel("Discharge [mm/day]")
    plt.title(title)
    plt.legend()
    plt.grid(True, linestyle=":")
    plt.tight_layout()
    _show_and_maybe_close(fig)

plot_fdc_sim(sim_trim.values, "FDC of simulated discharge (after warm-up)")

print("\n✅ Done.")
print(f"✅ Results NetCDF: {RESULTS_NC}")
