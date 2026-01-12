# -*- coding: utf-8 -*-
"""
Project: KWO_Hydrobricks
Script : analysis_split_period.py

Purpose
-------
Evaluate a HydroBricks Socont temperature-index configuration with land-cover differentiation
(ground vs. glacier) and HU-mapped radiation forcing using a fixed parameter set. The workflow runs a
strict 50/50 calibration/validation split within the forcing–observation intersection, computes metrics,
produces diagnostic plots, and writes a validation NetCDF.

Expected inputs (per catchment)
-------------------------------
data/<catchment>/working_dir/elevation_bands.csv
    - must include: elevation, ground_area, glacier_area
    - should include: slope, radiation
data/<catchment>/working_dir/unit_ids.tif
data/<catchment>/working_dir/forcing.nc
    - must contain variables: p, t and time dimension
data/<catchment>/working_dir/daily_potential_radiation.nc
data/<catchment>/discharge.csv
data/<catchment>/outline.shp
parameter_sets/<parameter_file>.txt
    - or an absolute parameter file path (see config in Section 1)

Outputs
-------
1) NetCDF (validation results):
   data/<catchment>/working_dir/results_validation_<catchment>_<timestamp>.nc

2) Console report:
   - time windows
   - KGE/NSE (cal with warm-up removed, val full)
   - water balance summary (after warm-up, full RUN)

3) Plots (shown; not saved by default):
   - hydrograph calibration (Qobs vs Qsim + precip + temp)
   - hydrograph validation  (Qobs vs Qsim + precip + temp)
   - monthly mean time series (cal & val)
   - monthly mean with % difference (cal & val)
   - mean monthly difference + mean monthly % difference (combined, dual axis)
   - regime plots (calendar-month mean discharge; cal & val)
   - aggregate water balance bar (mm)
   - FDC (cal) and FDC (val)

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
import HydroErr as he


# =============================================================================
# 1) USER SETTINGS (change only CATCHMENT_NAME in this block)
# =============================================================================
CATCHMENT_NAME = "ch_rhone"  # change catchment here
WARMUP_DAYS = 365


# --- option A (repo-local) ---
PARAMETER_FILE = Path("parameter_sets") / "parameters_ch_trift_stein_wenden_Reference_1.txt"

# --- option B (external) ---
# PARAMETER_FILE = Path(r"C:\KWO_Hydrobricks\parameter_sets_and_results\parameters_ch_rhone_kge_644_kge_2012_sceua_20260108_220330.txt")


# =============================================================================
# 2) RELATIVE PATH SETUP
# =============================================================================

try:
    SCRIPT_DIR = Path(__file__).resolve().parent
except NameError:
    # Fallback for rare interactive contexts (shouldn't happen when running the file)
    SCRIPT_DIR = Path.cwd().resolve()

# Repo root assumption (same as preprocessing):
# repo/
#   data/
#   python_scripts/
#     <this script somewhere under here>
PROJECT_ROOT = SCRIPT_DIR.parent.parent

DATA_DIR = PROJECT_ROOT / "data"
CATCH_DIR = DATA_DIR / CATCHMENT_NAME
WORKING_DIR = CATCH_DIR / "working_dir"
WORKING_DIR.mkdir(parents=True, exist_ok=True)

# Working_dir inputs (repo-standard)
ELEV_BANDS_CSV = WORKING_DIR / "elevation_bands.csv"
UNIT_IDS_TIF = WORKING_DIR / "unit_ids.tif"
FORCING_NC = WORKING_DIR / "forcing.nc"
RADIATION_NC = WORKING_DIR / "daily_potential_radiation.nc"

# Catchment inputs
DISCHARGE_CSV = CATCH_DIR / "discharge.csv"
OUTLINE_SHP = CATCH_DIR / "outline.shp"

# Parameter file:
# - if relative -> resolve relative to repo root (portable)
# - if absolute -> keep as is
PARAMETER_FILE = (PROJECT_ROOT / PARAMETER_FILE) if not PARAMETER_FILE.is_absolute() else PARAMETER_FILE

run_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
VAL_RESULTS_NC = WORKING_DIR / f"results_validation_{CATCHMENT_NAME}_{run_timestamp}.nc"

# =============================================================================
# 2.5) ABSOLUTE PATH SETUP (fallback if relative pathing fails)
# =============================================================================
USE_ABSOLUTE_PATHS = False

if USE_ABSOLUTE_PATHS:
    # 1) Absolute repo root (or any folder containing the same /data structure)
    REPO_ROOT_ABS = Path(r"C:\PATH\TO\YOUR\KWO_Hydrobricks_REPO")

    # 2) Derived folders
    DATA_DIR = REPO_ROOT_ABS / "data"
    CATCH_DIR = DATA_DIR / CATCHMENT_NAME
    WORKING_DIR = CATCH_DIR / "working_dir"
    WORKING_DIR.mkdir(parents=True, exist_ok=True)

    # 3) Required preprocessing outputs
    ELEV_BANDS_CSV = WORKING_DIR / "elevation_bands.csv"
    UNIT_IDS_TIF   = WORKING_DIR / "unit_ids.tif"
    FORCING_NC     = WORKING_DIR / "forcing.nc"
    RADIATION_NC   = WORKING_DIR / "daily_potential_radiation.nc"

    # 4) Catchment inputs
    DISCHARGE_CSV = CATCH_DIR / "discharge.csv"
    OUTLINE_SHP   = CATCH_DIR / "outline.shp"

    # 5) Parameter file (absolute path recommended for this fallback mode)
    PARAMETER_FILE = Path(r"C:\PATH\TO\parameter_sets\parameters_xxx.txt")

    # 6) Output file (validation NetCDF)
    run_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    VAL_RESULTS_NC = WORKING_DIR / f"results_validation_{CATCHMENT_NAME}_{run_timestamp}.nc"


# =============================================================================
# 3) PRINT EXPECTED OUTPUTS (for readability)
# =============================================================================
VAL_RESULTS_NC = WORKING_DIR / f"results_validation_{CATCHMENT_NAME}_{run_timestamp}.nc"

print("\n============================================================")
print("HydroBricks analysis (temp-index + land cover)")
print("============================================================")
print(f"Catchment : {CATCHMENT_NAME}")
print(f"Repo root : {PROJECT_ROOT}")
print(f"Working   : {WORKING_DIR}")
print(f"Warm-up   : {WARMUP_DAYS} days (applied to CAL only)")
print(f"Params    : {PARAMETER_FILE}")
print("\nWill create file:")
print(f" - {VAL_RESULTS_NC}")
print("\nPlots (shown; not saved):")
print(" - hydrograph_calibration")
print(" - hydrograph_validation")
print(" - monthly_means (cal & val)")
print(" - monthly_means_with_pctdiff (cal & val)")
print(" - mean_monthly_diff_and_pctdiff (dual axis, combined)")
print(" - regime_plot_calibration")
print(" - regime_plot_validation")
print(" - water_balance_mm")
print(" - fdc_calibration")
print(" - fdc_validation")
print("============================================================\n")


# =============================================================================
# PLOTTING BEHAVIOUR (Spyder-friendly)
# =============================================================================
# In Spyder, closing figures immediately after show() can result in "no plots shown".
# Keep CLOSE_FIGURES=False for interactive work. Set to True for batch runs.
SHOW_PLOTS = True
CLOSE_FIGURES = False

if SHOW_PLOTS:
    plt.ion()


def _show_and_maybe_close(fig=None):
    """Render figures reliably in Spyder/runfile and optionally close afterwards."""
    if SHOW_PLOTS:
        plt.show()
        plt.pause(0.001)  # forces GUI/Spyder plot rendering
    if CLOSE_FIGURES:
        if fig is None:
            plt.close("all")
        else:
            plt.close(fig)


# -----------------------------------------------------------------------------
# Plot styling conventions (do not touch outside requested changes)
# -----------------------------------------------------------------------------
LW_Q = 1.2          # thinner discharge lines
LW_TEMP = 1.2       # thinner temperature line
MS_Q = 4            # small marker size for regime/monthly plots

OBS_COLOR = "k"
OBS_LS = "-"
SIM_COLOR = "tab:blue"
SIM_LS = "--"
TEMP_COLOR = "orange"  




# =============================================================================
# 4) INPUT CHECKS
# =============================================================================
required = [
    ELEV_BANDS_CSV, UNIT_IDS_TIF, FORCING_NC, RADIATION_NC,
    DISCHARGE_CSV, OUTLINE_SHP, PARAMETER_FILE
]
for p in required:
    if not p.exists():
        raise FileNotFoundError(f"Missing required file: {p}")


# =============================================================================
# 5) HYDRO-UNITS (2 land covers: ground + glacier)
# =============================================================================
land_cover_types = ["ground", "glacier"]
land_cover_names = ["ground", "glacier"]

# Quick header check for required columns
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
# 6) FORCING + OBSERVATIONS
# =============================================================================
forcing = hb.Forcing(hydro_units)
forcing.load_from(str(FORCING_NC))

obs = hb.Observations()
obs.load_from_csv(
    DISCHARGE_CSV,
    column_time="Date",
    time_format="%d/%m/%Y",
    content={"discharge": "Discharge (mm/d)"},
)


# =============================================================================
# 7) RADIATION MAPPING (gridded potential radiation -> HU forcing variable)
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
# 8) TIME WINDOW: intersection of forcing and observations
# =============================================================================
ds_forc = xr.open_dataset(FORCING_NC)
t_forc = pd.to_datetime(ds_forc["time"].values)
forc_start, forc_end = t_forc.min(), t_forc.max()

t_obs = pd.to_datetime(obs.time)
obs_start, obs_end = t_obs.min(), t_obs.max()

RUN_START = max(obs_start, forc_start)
RUN_END = min(obs_end, forc_end)

print("=== Time windows ===")
print(f"  Forcing : {forc_start.date()} → {forc_end.date()}")
print(f"  Obs     : {obs_start.date()} → {obs_end.date()}")
print(f"→ RUN     : {RUN_START.date()} → {RUN_END.date()}")

mask_run = (t_obs >= RUN_START) & (t_obs <= RUN_END)
obs_run = hb.Observations()
obs_run.time = t_obs[mask_run]
obs_run.data = [np.array(obs.data[0])[mask_run]]


# =============================================================================
# 9) CAL/VAL SPLIT (strict 50/50 rule)
# =============================================================================
split_idx = len(obs_run.time) // 2
cal_start = obs_run.time.iloc[0]
cal_end = obs_run.time.iloc[split_idx - 1]
val_start = obs_run.time.iloc[split_idx]
val_end = obs_run.time.iloc[-1]

print("\n=== Cal/Val periods inside RUN ===")
print(f"  Calibration : {cal_start.date()} → {cal_end.date()}")
print(f"  Validation  : {val_start.date()} → {val_end.date()}")

mask_cal = (np.array(obs_run.time) >= cal_start) & (np.array(obs_run.time) <= cal_end)
obs_cal = hb.Observations()
obs_cal.time = np.array(obs_run.time)[mask_cal]
obs_cal.data = [np.array(obs_run.data[0])[mask_cal]]

mask_val = (np.array(obs_run.time) >= val_start) & (np.array(obs_run.time) <= val_end)
obs_val = hb.Observations()
obs_val.time = np.array(obs_run.time)[mask_val]
obs_val.data = [np.array(obs_run.data[0])[mask_val]]


# =============================================================================
# 10) MODEL FACTORY (fresh model per run)
# =============================================================================
def build_model(start, end, record_all=False):
    """Fresh Socont TI + land cover model instance for the given time window."""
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
# 11) PARAMETERS: create table from model, then load values from file
# =============================================================================
_param_model = build_model(cal_start, cal_end, record_all=False)
parameters = _param_model.generate_parameters()

# Add optional data parameters if missing (kept for compatibility with older param files)
existing_names = set(parameters.parameters["name"].astype(str))
if "precip_corr_factor" not in existing_names:
    parameters.add_data_parameter("precip_corr_factor", 1.0, min_value=0.7, max_value=1.3)
if "precip_gradient" not in existing_names:
    parameters.add_data_parameter("precip_gradient", 0.0, min_value=0.0, max_value=0.2)

# Fill undefined values with midpoints (prevents "undefined" when a parameter is not set by the file)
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

# Parameter names we *allow* to be set from file (must match your exported base names)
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

# ---- load "name = value" lines from PARAMETER_FILE ----
best_params = {}
valid_keys = set(parameters.allow_changing)

with open(PARAMETER_FILE, "r", encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if (not line) or line.startswith("#") or ("=" not in line):
            continue

        key, val = line.split("=", 1)
        key = key.strip()
        if key not in valid_keys:
            continue  # ignore performance metrics, headers, etc.

        try:
            best_params[key] = float(val)
        except ValueError:
            continue

parameters.set_values(best_params, check_range=False)

print("\n[Parameters] Loaded from file:")
for k in parameters.allow_changing:
    if k in best_params:
        print(f"  {k} = {best_params[k]:.6f}")


# =============================================================================
# 12) RUN CAL & VAL (dump validation outputs to NetCDF)
# =============================================================================
def run_and_dump(start, end, out_nc=None):
    """
    Run model for [start, end].

    IMPORTANT (HydroBricks 0.7.x):
    - dump_outputs() expects a DIRECTORY, not a .nc filepath.
    - It writes WORKING_DIR/results.nc by default.
    - We then copy results.nc to the requested out_nc filename.
    """
    record_all = out_nc is not None
    m = build_model(start, end, record_all=record_all)
    m.run(parameters=parameters, forcing=forcing)

    if out_nc is not None:
        out_nc = Path(out_nc)
        out_nc.parent.mkdir(parents=True, exist_ok=True)

        # HydroBricks writes "results.nc" into the output directory
        m.dump_outputs(str(WORKING_DIR))
        src_nc = WORKING_DIR / "results.nc"
        shutil.copy(src_nc, out_nc)
        print(f"[NetCDF] Validation outputs saved to: {out_nc}")

    return m.get_outlet_discharge()


sim_cal_full = run_and_dump(cal_start, cal_end, out_nc=None)
sim_val_full = run_and_dump(val_start, val_end, out_nc=VAL_RESULTS_NC)


# =============================================================================
# 13) METRICS (warm-up applied to CAL only)
# =============================================================================
obs_cal_series = pd.Series(obs_cal.data[0], index=pd.to_datetime(obs_cal.time))
sim_cal_series = pd.Series(sim_cal_full, index=pd.to_datetime(obs_cal.time))

obs_val_series = pd.Series(obs_val.data[0], index=pd.to_datetime(obs_val.time))
sim_val_series = pd.Series(sim_val_full, index=pd.to_datetime(obs_val.time))

obs_cal_trim = obs_cal_series.iloc[WARMUP_DAYS:]
sim_cal_trim = sim_cal_series.iloc[WARMUP_DAYS:]

kge_cal = he.kge_2012(sim_cal_trim.values, obs_cal_trim.values)
nse_cal = he.nse(sim_cal_trim.values, obs_cal_trim.values)
kge_val = he.kge_2012(sim_val_series.values, obs_val_series.values)
nse_val = he.nse(sim_val_series.values, obs_val_series.values)

print(f"\n==== Performance Report ({CATCHMENT_NAME}) ====")
print(f"Calibration : {cal_start.date()} → {cal_end.date()}  |  KGE = {kge_cal:.3f}, NSE = {nse_cal:.3f}")
print(f"Validation  : {val_start.date()} → {val_end.date()}  |  KGE = {kge_val:.3f}, NSE = {nse_val:.3f}")


# =============================================================================
# 14) FORCING SERIES (catchment-mean P and T for plotting & water balance)
# =============================================================================
precip_ds = ds_forc["p"].sel(time=slice(RUN_START, RUN_END))
temp_ds = ds_forc["t"].sel(time=slice(RUN_START, RUN_END))

precip_mean = precip_ds.mean(dim="hydro_units").values
temp_mean = temp_ds.mean(dim="hydro_units").values

precip_series = pd.Series(precip_mean, index=pd.to_datetime(obs_run.time))
temp_series = pd.Series(temp_mean, index=pd.to_datetime(obs_run.time))

precip_cal_full = precip_series.loc[obs_cal_series.index]
precip_cal = precip_cal_full.iloc[WARMUP_DAYS:]
precip_val = precip_series.loc[obs_val_series.index]

temp_cal_full = temp_series.loc[obs_cal_series.index]
temp_cal = temp_cal_full.iloc[WARMUP_DAYS:]
temp_val = temp_series.loc[obs_val_series.index]


# =============================================================================
# 15) PLOTS (shown; not saved)
# =============================================================================
def plot_hydrograph(obs_s, sim_s, precip_vals, temp_vals, title):
    fig, ax1 = plt.subplots(figsize=(12, 6))

    # Discharge: consistent styling across all plots
    l_obs, = ax1.plot(
        obs_s.index, obs_s.values,
        color=OBS_COLOR, linestyle=OBS_LS, linewidth=LW_Q,
        label="Observed discharge"
    )
    l_sim, = ax1.plot(
        sim_s.index, sim_s.values,
        color=SIM_COLOR, linestyle=SIM_LS, linewidth=LW_Q,
        label="Simulated discharge"
    )
    ax1.set_ylabel("Discharge [mm/day]")
    ax1.set_xlabel("Time")
    ax1.tick_params(axis="x", rotation=45)
    ax1.grid(True, linestyle="dotted")

    # Precipitation: secondary axis (bars)
    ax2 = ax1.twinx()
    bars = ax2.bar(
        obs_s.index, -precip_vals,
        width=1, alpha=0.3,
        label="Precipitation"
    )
    ax2.set_ylabel("Precipitation [mm/day]")
    ax2.set_ylim(bottom=-np.max(precip_vals), top=0)

    # Temperature: third axis (yellow line)
    ax3 = ax1.twinx()
    ax3.spines["right"].set_position(("axes", 1.1))
    l_temp, = ax3.plot(
        obs_s.index, temp_vals,
        color=TEMP_COLOR, linewidth=LW_TEMP,
        label="Temperature"
    )
    ax3.set_ylabel("Temperature [°C]")

    # Legend: include discharge + precip + temp in one legend (requested)
    handles = [l_obs, l_sim, bars, l_temp]
    labels = [h.get_label() for h in handles]
    ax1.legend(handles, labels, loc="upper left")

    plt.title(title)
    plt.tight_layout()
    _show_and_maybe_close(fig)


plot_hydrograph(
    obs_cal_trim,
    sim_cal_trim,
    precip_cal.values,
    temp_cal.values,
    f"{CATCHMENT_NAME} Calibration ({cal_start.date()} → {cal_end.date()}) | KGE={kge_cal:.3f}, NSE={nse_cal:.3f}",
)

plot_hydrograph(
    obs_val_series,
    sim_val_series,
    precip_val.values,
    temp_val.values,
    f"{CATCHMENT_NAME} Validation ({val_start.date()} → {val_end.date()}) | KGE={kge_val:.3f}, NSE={nse_val:.3f}",
)


# --- monthly aggregation (mean) ---
obs_cal_df = pd.DataFrame({"obs": obs_cal_trim.values}, index=obs_cal_trim.index)
sim_cal_df = pd.DataFrame({"sim": sim_cal_trim.values}, index=sim_cal_trim.index)
obs_val_df = pd.DataFrame({"obs": obs_val_series.values}, index=obs_val_series.index)
sim_val_df = pd.DataFrame({"sim": sim_val_series.values}, index=sim_val_series.index)

# pandas warning fix: "M" -> "ME"
monthly_obs_cal = obs_cal_df["obs"].resample("ME").mean()
monthly_sim_cal = sim_cal_df["sim"].resample("ME").mean()
monthly_obs_val = obs_val_df["obs"].resample("ME").mean()
monthly_sim_val = sim_val_df["sim"].resample("ME").mean()

fig, axes = plt.subplots(2, 1, figsize=(12, 8), sharey=True)

axes[0].plot(
    monthly_obs_cal.index, monthly_obs_cal,
    color=OBS_COLOR, linestyle=OBS_LS, linewidth=LW_Q,
    marker="o", markersize=MS_Q,
    label="Observed discharge",
)
axes[0].plot(
    monthly_sim_cal.index, monthly_sim_cal,
    color=SIM_COLOR, linestyle=SIM_LS, linewidth=LW_Q,
    marker="o", markersize=MS_Q,
    label="Simulated discharge",
)
axes[0].set_title(f"Calibration Monthly (KGE={kge_cal:.2f}, NSE={nse_cal:.2f})")
axes[0].set_ylabel("Mean Discharge [mm/day]")
axes[0].legend()
axes[0].grid(True, linestyle=":")

axes[1].plot(
    monthly_obs_val.index, monthly_obs_val,
    color=OBS_COLOR, linestyle=OBS_LS, linewidth=LW_Q,
    marker="o", markersize=MS_Q,
    label="Observed discharge",
)
axes[1].plot(
    monthly_sim_val.index, monthly_sim_val,
    color=SIM_COLOR, linestyle=SIM_LS, linewidth=LW_Q,
    marker="o", markersize=MS_Q,
    label="Simulated discharge",
)
axes[1].set_title(f"Validation Monthly (KGE={kge_val:.2f}, NSE={nse_val:.2f})")
axes[1].set_ylabel("Mean Discharge [mm/day]")
axes[1].set_xlabel("Month")
axes[1].legend()
axes[1].grid(True, linestyle=":")

plt.tight_layout()
_show_and_maybe_close(fig)


def plot_monthly_with_pctdiff(obs_ser, sim_ser, title):
    # protect against division by zero
    denom = obs_ser.replace(0, np.nan)
    pct = (sim_ser - obs_ser) / denom * 100
    x = np.arange(len(obs_ser))

    fig, ax1 = plt.subplots(figsize=(14, 6))
    ax1.bar(x - 0.2, obs_ser.values, 0.4, label="Obs")
    ax1.bar(x + 0.2, sim_ser.values, 0.4, label="Sim")
    ax1.set_xticks(x)
    ax1.set_xticklabels(obs_ser.index.strftime("%Y-%m"), rotation=45)
    ax1.set_ylabel("Mean [mm/day]")
    ax1.legend(loc="upper left")
    ax1.grid(True, linestyle=":")

    ax2 = ax1.twinx()
    ax2.plot(x, pct.values, "k-o", label="% Diff", linewidth=LW_Q, markersize=MS_Q)
    ax2.axhline(0, color="gray", ls="--", linewidth=0.8)
    ax2.set_ylabel("% Difference")
    ax2.legend(loc="upper right")

    plt.title(title)
    plt.tight_layout()
    return fig


fig = plot_monthly_with_pctdiff(
    monthly_obs_cal, monthly_sim_cal,
    f"Calibration Monthly\nKGE={kge_cal:.2f} NSE={nse_cal:.2f}"
)
_show_and_maybe_close(fig)

fig = plot_monthly_with_pctdiff(
    monthly_obs_val, monthly_sim_val,
    f"Validation Monthly\nKGE={kge_val:.2f} NSE={nse_val:.2f}"
)
_show_and_maybe_close(fig)


# --- mean differences per calendar month (sim - obs) ---
full_obs = pd.concat([obs_cal_df["obs"], obs_val_df["obs"]])
full_sim = pd.concat([sim_cal_df["sim"], sim_val_df["sim"]])
full_df = pd.DataFrame({"obs": full_obs, "sim": full_sim})
full_df["month"] = full_df.index.month

# pandas warning fix: avoid groupby.apply on full df
monthly_avg_diff = (full_df["sim"] - full_df["obs"]).groupby(full_df["month"]).mean()
monthly_pct_diff = (
    ((full_df["sim"] - full_df["obs"]) / full_df["obs"].replace(0, np.nan) * 100)
    .groupby(full_df["month"]).mean()
)

# --- combined plot: absolute (left axis) + relative (right axis) ---
months = np.arange(12)
month_labels = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]

fig, ax1 = plt.subplots(figsize=(10, 4))

abs_vals = monthly_avg_diff.reindex(np.arange(1, 13)).values
pct_vals = monthly_pct_diff.reindex(np.arange(1, 13)).values

# Align zero-lines by using symmetric y-lims on both axes
max_abs = np.nanmax(np.abs(abs_vals)) if np.any(np.isfinite(abs_vals)) else 1.0
max_pct = np.nanmax(np.abs(pct_vals)) if np.any(np.isfinite(pct_vals)) else 1.0

pad_abs = 1.10 * max_abs
pad_pct = 1.10 * max_pct

ax1.set_ylim(-pad_abs, pad_abs)
ax2 = ax1.twinx()
ax2.set_ylim(-pad_pct, pad_pct)

# Bars: darker blue (absolute), lighter blue (relative)
ax1.bar(
    months - 0.18, abs_vals, width=0.36,
    color=SIM_COLOR, alpha=0.9, edgecolor="black",
    label="Mean difference (Sim - Obs) [mm/day]"
)
ax2.bar(
    months + 0.18, pct_vals, width=0.36,
    color=SIM_COLOR, alpha=0.35, edgecolor="black",
    label="Mean percent difference (Sim vs Obs) [%]"
)

ax1.axhline(0, color="black", linestyle="--", linewidth=0.8)

ax1.set_xticks(months)
ax1.set_xticklabels(month_labels, rotation=0)

ax1.set_ylabel("Mean Difference [mm/day]")
ax2.set_ylabel("Mean Difference [%]")

ax1.set_title(f"{CATCHMENT_NAME} – Mean Monthly Difference (absolute & relative)")
ax1.grid(True, linestyle=":")

# One combined legend
h1, l1 = ax1.get_legend_handles_labels()
h2, l2 = ax2.get_legend_handles_labels()
ax1.legend(h1 + h2, l1 + l2, loc="upper left")

plt.tight_layout()
_show_and_maybe_close(fig)


# --- regime plots (calendar-month mean discharge; requested style identical) ---
def plot_regime_calendar_month(obs_s, sim_s, title):
    df = pd.DataFrame({"obs": obs_s.values, "sim": sim_s.values}, index=pd.to_datetime(obs_s.index))
    reg_obs = df["obs"].groupby(df.index.month).mean().reindex(np.arange(1, 13))
    reg_sim = df["sim"].groupby(df.index.month).mean().reindex(np.arange(1, 13))

    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.plot(
        months, reg_obs.values,
        color=OBS_COLOR, linestyle=OBS_LS, linewidth=LW_Q,
        marker="o", markersize=MS_Q,
        label="Observed"
    )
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
    ax.grid(True, linestyle=":")
    ax.legend(loc="upper right")
    ax.set_title(title)

    plt.tight_layout()
    _show_and_maybe_close(fig)


plot_regime_calendar_month(
    obs_cal_trim, sim_cal_trim,
    f"{CATCHMENT_NAME} – Mean Monthly Discharge Regime (Calibration)"
)

plot_regime_calendar_month(
    obs_val_series, sim_val_series,
    f"{CATCHMENT_NAME} – Mean Monthly Discharge Regime (Validation)"
)


# =============================================================================
# 16) WATER BALANCE (mm) after warm-up (RUN window)
# =============================================================================
obs_full_series = pd.Series(obs_run.data[0], index=pd.to_datetime(obs_run.time))
sim_full = np.concatenate([sim_cal_full, sim_val_full])
sim_full_series = pd.Series(sim_full, index=pd.to_datetime(obs_run.time))

precip_post_wu = precip_series.iloc[WARMUP_DAYS:]
obs_post_wu = obs_full_series.iloc[WARMUP_DAYS:]
sim_post_wu = sim_full_series.iloc[WARMUP_DAYS:]

total_precip = precip_post_wu.sum()
total_obs = obs_post_wu.sum()
total_sim = sim_post_wu.sum()

print("\n=== Water Balance After Warm-up (RUN window) ===")
print(f"Total precipitation input:      {total_precip:.1f} mm")
print(f"Total observed discharge:       {total_obs:.1f} mm")
print(f"Total simulated discharge:      {total_sim:.1f} mm")

fig, ax = plt.subplots(figsize=(6, 4))
labels = ["Precipitation", "Obs discharge", "Sim discharge"]
values = [total_precip, total_obs, total_sim]
ax.bar(labels, values)
ax.set_ylabel("Total [mm]")
ax.set_title("Aggregate Water Balance After Warm-up (RUN window)")
for i, v in enumerate(values):
    ax.text(i, v * 1.02, f"{v:.0f}", ha="center")
ax.grid(True, which="both", linestyle=":")
plt.tight_layout()
_show_and_maybe_close(fig)


# =============================================================================
# 17) FLOW DURATION CURVES (shown; not saved)
# =============================================================================
def plot_fdc(obs_arr, sim_arr, title):
    obs_sorted = np.sort(obs_arr)[::-1]
    sim_sorted = np.sort(sim_arr)[::-1]
    p = np.arange(1, len(obs_arr) + 1) / len(obs_arr) * 100

    fig = plt.figure(figsize=(6, 4))
    plt.plot(p, obs_sorted, color=OBS_COLOR, linestyle=OBS_LS, linewidth=LW_Q, label="Observed discharge")
    plt.plot(p, sim_sorted, color=SIM_COLOR, linestyle=SIM_LS, linewidth=LW_Q, label="Simulated discharge")
    plt.xlabel("Exceedance probability [%]")
    plt.ylabel("Discharge [mm/day]")
    plt.title(title)
    plt.legend()
    plt.grid(True, linestyle=":")
    plt.tight_layout()
    _show_and_maybe_close(fig)


plot_fdc(obs_cal_trim.values, sim_cal_trim.values, "Calibration FDC")
plot_fdc(obs_val_series.values, sim_val_series.values, "Validation FDC")

print("\n✅ Done.")
print(f"✅ Validation NetCDF: {VAL_RESULTS_NC}")
