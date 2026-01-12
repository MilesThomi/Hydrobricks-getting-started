# -*- coding: utf-8 -*-
"""
Project: KWO_Hydrobricks
Script : analysis_wholeperiod.py

Purpose
-------
Evaluate a HydroBricks Socont temperature-index configuration with land-cover differentiation
(ground vs. glacier) and HU-mapped radiation forcing using a fixed parameter set. The workflow runs a
single continuous simulation over the forcing–observation intersection (no cal/val split), computes
metrics after warm-up, produces diagnostic plots, and writes a results NetCDF.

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
1) NetCDF (simulation results):
   data/<catchment>/working_dir/results_analysis_<catchment>_<timestamp>.nc

2) Console report:
   - time windows
   - KGE/NSE (after warm-up)
   - water balance summary (after warm-up, full RUN)

3) Plots (shown; not saved by default):
   - hydrograph (Qobs vs Qsim + precip + temp) after warm-up
   - monthly mean time series (after warm-up)
   - monthly mean with %diff (after warm-up)
   - mean monthly diff + mean monthly %diff (calendar-month means; dual axis)
   - regime plot (calendar-month mean discharge)
   - aggregate water balance bar (mm)
   - FDC (after warm-up)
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
CATCHMENT_NAME =  "ch_rhone"  # change catchment here
WARMUP_DAYS = 365

# --- option A (repo-local) ---
PARAMETER_FILE = Path("parameter_sets") / "parameters_ch_trift_stein_wenden_Reference_2.txt"

# --- option B (external) ---
# PARAMETER_FILE = Path(r"C:\KWO_Hydrobricks\parameter_sets_and_results\parameters_xxx.txt")


# =============================================================================
# 2) RELATIVE PATH SETUP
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

DISCHARGE_CSV = CATCH_DIR / "discharge.csv"
OUTLINE_SHP = CATCH_DIR / "outline.shp"

PARAMETER_FILE = (PROJECT_ROOT / PARAMETER_FILE) if not PARAMETER_FILE.is_absolute() else PARAMETER_FILE

run_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
RESULTS_NC = WORKING_DIR / f"results_analysis_{CATCHMENT_NAME}_{run_timestamp}.nc"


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

    DISCHARGE_CSV = CATCH_DIR / "discharge.csv"
    OUTLINE_SHP   = CATCH_DIR / "outline.shp"

    PARAMETER_FILE = Path(r"C:\PATH\TO\parameter_sets\parameters_xxx.txt")

    run_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    RESULTS_NC = WORKING_DIR / f"results_analysis_{CATCHMENT_NAME}_{run_timestamp}.nc"


# =============================================================================
# 3) PRINT EXPECTED OUTPUTS (for readability)
# =============================================================================
print("\n============================================================")
print("HydroBricks analysis (temp-index + land cover) — WHOLE PERIOD")
print("============================================================")
print(f"Catchment : {CATCHMENT_NAME}")
print(f"Repo root : {PROJECT_ROOT}")
print(f"Working   : {WORKING_DIR}")
print(f"Warm-up   : {WARMUP_DAYS} days (applied to ALL metrics/plots)")
print(f"Params    : {PARAMETER_FILE}")
print("\nWill create file:")
print(f" - {RESULTS_NC}")
print("\nPlots (shown; not saved):")
print(" - hydrograph (after warm-up)")
print(" - monthly_means (after warm-up)")
print(" - monthly_means_with_pctdiff (after warm-up)")
print(" - mean_monthly_diff_and_pctdiff (calendar-month means, dual axis)")
print(" - regime_plot (calendar-month mean discharge)")
print(" - water_balance_mm (after warm-up)")
print(" - fdc (after warm-up)")
print("============================================================\n")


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

# Styling conventions
LW_Q = 1.2
LW_TEMP = 1.2
MS_Q = 4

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

if len(obs_run.time) <= WARMUP_DAYS + 10:
    raise ValueError(
        f"RUN window too short ({len(obs_run.time)} days) for WARMUP_DAYS={WARMUP_DAYS}. "
        "Reduce warm-up or use a longer period."
    )


# =============================================================================
# 9) MODEL FACTORY (fresh model per run)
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
# 10) PARAMETERS: create table from model, then load values from file
# =============================================================================
_param_model = build_model(RUN_START, RUN_END, record_all=False)
parameters = _param_model.generate_parameters()

existing_names = set(parameters.parameters["name"].astype(str))
if "precip_corr_factor" not in existing_names:
    parameters.add_data_parameter("precip_corr_factor", 1.0, min_value=0.7, max_value=1.3)
if "precip_gradient" not in existing_names:
    parameters.add_data_parameter("precip_gradient", 0.0, min_value=0.0, max_value=0.2)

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
            continue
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
# 11) RUN (whole RUN window) + DUMP OUTPUTS
# =============================================================================
def run_and_dump(start, end, out_nc):
    m = build_model(start, end, record_all=True)
    m.run(parameters=parameters, forcing=forcing)

    out_nc = Path(out_nc)
    out_nc.parent.mkdir(parents=True, exist_ok=True)

    # HydroBricks writes "results.nc" into the output directory
    m.dump_outputs(str(WORKING_DIR))
    src_nc = WORKING_DIR / "results.nc"
    shutil.copy(src_nc, out_nc)
    print(f"[NetCDF] Outputs saved to: {out_nc}")

    return m.get_outlet_discharge()

sim_run_full = run_and_dump(RUN_START, RUN_END, out_nc=RESULTS_NC)

obs_run_series = pd.Series(obs_run.data[0], index=pd.to_datetime(obs_run.time))
sim_run_series = pd.Series(sim_run_full, index=pd.to_datetime(obs_run.time))

# Warm-up trimming for all analysis outputs
obs_trim = obs_run_series.iloc[WARMUP_DAYS:]
sim_trim = sim_run_series.iloc[WARMUP_DAYS:]


# =============================================================================
# 12) METRICS (after warm-up)
# =============================================================================
kge_run = he.kge_2012(sim_trim.values, obs_trim.values)
nse_run = he.nse(sim_trim.values, obs_trim.values)

print(f"\n==== Performance Report ({CATCHMENT_NAME}) ====")
print(f"RUN (after warm-up) : {obs_trim.index.min().date()} → {obs_trim.index.max().date()}  |  "
      f"KGE = {kge_run:.3f}, NSE = {nse_run:.3f}")


# =============================================================================
# 13) FORCING SERIES (catchment-mean P and T, aligned to RUN)
# =============================================================================
precip_ds = ds_forc["p"].sel(time=slice(RUN_START, RUN_END))
temp_ds = ds_forc["t"].sel(time=slice(RUN_START, RUN_END))

precip_mean = precip_ds.mean(dim="hydro_units").values
temp_mean = temp_ds.mean(dim="hydro_units").values

precip_series = pd.Series(precip_mean, index=pd.to_datetime(obs_run.time))
temp_series = pd.Series(temp_mean, index=pd.to_datetime(obs_run.time))

precip_trim = precip_series.iloc[WARMUP_DAYS:]
temp_trim = temp_series.iloc[WARMUP_DAYS:]


# =============================================================================
# 14) PLOTS (after warm-up; shown; not saved)
# =============================================================================
def plot_hydrograph(obs_s, sim_s, precip_vals, temp_vals, title):
    fig, ax1 = plt.subplots(figsize=(12, 6))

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

    ax2 = ax1.twinx()
    bars = ax2.bar(
        obs_s.index, -precip_vals,
        width=1, alpha=0.3,
        label="Precipitation"
    )
    ax2.set_ylabel("Precipitation [mm/day]")
    ax2.set_ylim(bottom=-np.max(precip_vals), top=0)

    ax3 = ax1.twinx()
    ax3.spines["right"].set_position(("axes", 1.1))
    l_temp, = ax3.plot(
        obs_s.index, temp_vals,
        color=TEMP_COLOR, linewidth=LW_TEMP,
        label="Temperature"
    )
    ax3.set_ylabel("Temperature [°C]")

    handles = [l_obs, l_sim, bars, l_temp]
    labels = [h.get_label() for h in handles]
    ax1.legend(handles, labels, loc="upper left")

    plt.title(title)
    plt.tight_layout()
    _show_and_maybe_close(fig)

plot_hydrograph(
    obs_trim, sim_trim,
    precip_trim.values, temp_trim.values,
    f"{CATCHMENT_NAME} RUN (after warm-up) | KGE={kge_run:.3f}, NSE={nse_run:.3f}"
)

# --- monthly aggregation (mean) after warm-up ---
obs_df = pd.DataFrame({"obs": obs_trim.values}, index=obs_trim.index)
sim_df = pd.DataFrame({"sim": sim_trim.values}, index=sim_trim.index)

monthly_obs = obs_df["obs"].resample("ME").mean()
monthly_sim = sim_df["sim"].resample("ME").mean()

fig, ax = plt.subplots(figsize=(12, 4.5))
ax.plot(
    monthly_obs.index, monthly_obs,
    color=OBS_COLOR, linestyle=OBS_LS, linewidth=LW_Q,
    marker="o", markersize=MS_Q,
    label="Observed discharge",
)
ax.plot(
    monthly_sim.index, monthly_sim,
    color=SIM_COLOR, linestyle=SIM_LS, linewidth=LW_Q,
    marker="o", markersize=MS_Q,
    label="Simulated discharge",
)
ax.set_title(f"Monthly mean discharge (after warm-up) | KGE={kge_run:.2f}, NSE={nse_run:.2f}")
ax.set_ylabel("Mean discharge [mm/day]")
ax.set_xlabel("Month")
ax.grid(True, linestyle=":")
ax.legend()
plt.tight_layout()
_show_and_maybe_close(fig)

def plot_monthly_with_pctdiff(obs_ser, sim_ser, title):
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
    ax2.plot(x, pct.values, "k-o", linewidth=LW_Q, markersize=MS_Q, label="% Diff")
    ax2.axhline(0, color="gray", ls="--", linewidth=0.8)
    ax2.set_ylabel("% Difference")
    ax2.legend(loc="upper right")

    plt.title(title)
    plt.tight_layout()
    return fig

fig = plot_monthly_with_pctdiff(
    monthly_obs, monthly_sim,
    f"Monthly mean discharge (after warm-up)\nKGE={kge_run:.2f} NSE={nse_run:.2f}"
)
_show_and_maybe_close(fig)

# --- mean differences per calendar month (sim - obs) after warm-up ---
full_df = pd.DataFrame({"obs": obs_trim, "sim": sim_trim})
monthly_avg_diff = (full_df["sim"] - full_df["obs"]).groupby(full_df.index.month).mean()
monthly_pct_diff = (
    ((full_df["sim"] - full_df["obs"]) / full_df["obs"].replace(0, np.nan) * 100)
    .groupby(full_df.index.month).mean()
)

months = np.arange(12)
month_labels = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]

abs_vals = monthly_avg_diff.reindex(np.arange(1, 13)).values
pct_vals = monthly_pct_diff.reindex(np.arange(1, 13)).values

fig, ax1 = plt.subplots(figsize=(10, 4))
max_abs = np.nanmax(np.abs(abs_vals)) if np.any(np.isfinite(abs_vals)) else 1.0
max_pct = np.nanmax(np.abs(pct_vals)) if np.any(np.isfinite(pct_vals)) else 1.0

ax1.set_ylim(-1.10 * max_abs, 1.10 * max_abs)
ax2 = ax1.twinx()
ax2.set_ylim(-1.10 * max_pct, 1.10 * max_pct)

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
ax1.set_xticklabels(month_labels)

ax1.set_ylabel("Mean difference [mm/day]")
ax2.set_ylabel("Mean difference [%]")
ax1.set_title(f"{CATCHMENT_NAME} – Mean Monthly Difference (absolute & relative) (after warm-up)")
ax1.grid(True, linestyle=":")

h1, l1 = ax1.get_legend_handles_labels()
h2, l2 = ax2.get_legend_handles_labels()
ax1.legend(h1 + h2, l1 + l2, loc="upper left")

plt.tight_layout()
_show_and_maybe_close(fig)

# --- regime plot (calendar-month mean discharge) after warm-up ---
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
    obs_trim, sim_trim,
    f"{CATCHMENT_NAME} – Mean Monthly Discharge Regime (after warm-up)"
)


# =============================================================================
# 15) WATER BALANCE (mm) after warm-up (RUN window)
# =============================================================================
total_precip = precip_trim.sum()
total_obs = obs_trim.sum()
total_sim = sim_trim.sum()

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
# 16) FLOW DURATION CURVE (after warm-up)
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

plot_fdc(obs_trim.values, sim_trim.values, "FDC (after warm-up)")

print("\n✅ Done.")
print(f"✅ Results NetCDF: {RESULTS_NC}")
