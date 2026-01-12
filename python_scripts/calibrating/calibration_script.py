# -*- coding: utf-8 -*-
"""
Project: KWO_Hydrobricks
Script : calibration_tempindex_landcover.py

Purpose
-------
Calibrate a HydroBricks Socont temperature-index configuration with land-cover differentiation
(ground vs. glacier) and HU-mapped radiation forcing using SpotPy. The workflow applies a strict 50/50
calibration/validation split within the forcing–observation intersection and exports the best parameter set.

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

Outputs
-------
1) SpotPy database (CSV):
   data/<catchment>/working_dir/spotpy_<catchment>_<objective>_<sampler>_<timestamp>.csv

2) Validation NetCDF copy:
   data/<catchment>/working_dir/results_val_XX.nc

3) Exported best parameter set:
   parameter_sets_and_results/parameters_<catchment>_<scoretag>_<objective>_<sampler>_<timestamp>.txt

Plots
-----
- calibration hydrograph (Qobs vs Qsim + forcing overlays)
- validation hydrograph (Qobs vs Qsim + forcing overlays)
- aggregate water balance bar plot (mm)
- FDC calibration and validation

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
import spotpy
import hydrobricks as hb
import hydrobricks.models as models
import HydroErr as he


# =============================================================================
# 1) USER SETTINGS (change only CATCHMENT_NAME in this block)
# =============================================================================
CATCHMENT_NAME = "ch_rhone"  # change catchment here 


# Objective options: 'kge_2012' | 'nse' | 'log_kge'
OBJECTIVE = "kge_2012"

# Sampler options: 'sceua' | 'mc' | 'lhs' | 'demcz'
SAMPLER = "sceua"
N_ITER = 50  # increase for real runs (around 2000-5000 are recommended)


WARMUP_DAYS = 365

# =============================================================================
# 2) RELATIVE PATH SETUP
# =============================================================================
try:
    SCRIPT_DIR = Path(__file__).resolve().parent
except NameError:
    # Fallback for interactive contexts (shouldn't be needed if you run the file)
    SCRIPT_DIR = Path.cwd().resolve()

# --- preprocessing-style repo root assumption ---
# repo/
#   data/
#   python_scripts/
PROJECT_ROOT = SCRIPT_DIR.parent.parent

DATA_DIR = PROJECT_ROOT / "data"
CATCH_DIR = DATA_DIR / CATCHMENT_NAME
WORKING_DIR = CATCH_DIR / "working_dir"
WORKING_DIR.mkdir(parents=True, exist_ok=True)

# Preprocessing outputs (expected)
ELEV_BANDS_CSV = WORKING_DIR / "elevation_bands.csv"          # must include ground_area & glacier_area
UNIT_IDS_TIF = WORKING_DIR / "unit_ids.tif"
FORCING_NC = WORKING_DIR / "forcing.nc"
RADIATION_NC = WORKING_DIR / "daily_potential_radiation.nc"

# Catchment inputs
DISCHARGE_CSV = CATCH_DIR / "discharge.csv"
OUTLINE_SHP = CATCH_DIR / "outline.shp"

# Repo-wide output folder (portable)
# (recommended: keep calibration outputs OUT of C:\ and inside the repo)
PARAM_OUT_DIR = PROJECT_ROOT / "parameter_sets_and_results"
PARAM_OUT_DIR.mkdir(parents=True, exist_ok=True)


# =============================================================================
# 2.5) ABSOLUTE PATH SETUP (fallback if relative pathing fails)
# =============================================================================
USE_ABSOLUTE_PATHS = False

if USE_ABSOLUTE_PATHS:
    # 1) Absolute repo root (or folder containing /data)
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

    # 5) Output folder for exported parameter sets (absolute)
    # (can be inside or outside the repo)
    PARAM_OUT_DIR = Path(r"C:\PATH\TO\parameter_sets_and_results")
    PARAM_OUT_DIR.mkdir(parents=True, exist_ok=True)



# =============================================================================
# 3) PRINT EXPECTED OUTPUTS (for repo readability)
# =============================================================================
run_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

print("\n============================================================")
print("HydroBricks calibration (temp-index + land cover)")
print("============================================================")
print(f"Catchment : {CATCHMENT_NAME}")
print(f"Objective : {OBJECTIVE}")
print(f"Sampler   : {SAMPLER}")
print(f"Iterations: {N_ITER}")
print(f"Repo root : {PROJECT_ROOT}")
print(f"Working   : {WORKING_DIR}")
print("\nWill create files:")
print(f" - {WORKING_DIR / f'spotpy_{CATCHMENT_NAME}_{OBJECTIVE}_{SAMPLER}_{run_timestamp}.csv'}")
print(f" - {WORKING_DIR / 'results_val_XX.nc'}")
print(f" - {PARAM_OUT_DIR / f'parameters_{CATCHMENT_NAME}_{OBJECTIVE}_{run_timestamp}.txt'}")
print("\nPlots:")
print(" - hydrograph_calibration (shown)")
print(" - hydrograph_validation (shown)")
print(" - water_balance_mm (shown)")
print(" - fdc_calibration (shown)")
print(" - fdc_validation (shown)")
print("============================================================\n")


# =============================================================================
# 4) INPUT CHECKS
# =============================================================================
required = [ELEV_BANDS_CSV, UNIT_IDS_TIF, FORCING_NC, RADIATION_NC, DISCHARGE_CSV, OUTLINE_SHP]
for p in required:
    if not p.exists():
        raise FileNotFoundError(f"Missing required file: {p}")


# =============================================================================
# 5) HYDRO-UNITS (2 land covers: ground + glacier)
# =============================================================================
land_cover_types = ["ground", "glacier"]
land_cover_names = ["ground", "glacier"]
hydro_units = hb.HydroUnits(land_cover_types, land_cover_names)

# Ensure required columns exist (robust to case differences)
_cols = pd.read_csv(ELEV_BANDS_CSV, nrows=1).columns.map(str)
need = {"ground_area", "glacier_area"}
if not need.issubset({c.strip().lower() for c in _cols}):
    raise KeyError("elevation_bands.csv must include 'ground_area' and 'glacier_area' columns.")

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
# 7) RADIATION MAPPING (gridded potential radiation → HU forcing variable)
# =============================================================================
# Note: This is kept consistent with your current working approach.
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
    """Return a fresh Socont instance (prevents output/forcing linkage side-effects)."""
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
# 11) PARAMETERS (discover from model, then allow calibration subset)
# =============================================================================
_param_model = build_model(cal_start, cal_end, record_all=False)
parameters = _param_model.generate_parameters()

# Add optional data parameters if missing
existing_names = set(parameters.parameters["name"].astype(str))
if "precip_corr_factor" not in existing_names:
    parameters.add_data_parameter("precip_corr_factor", 1.0, min_value=0.7, max_value=1.3)
if "precip_gradient" not in existing_names:
    parameters.add_data_parameter("precip_gradient", 0.0, min_value=0.0, max_value=0.2)

# Common constraint (if both exist)
if {"k_slow_1", "k_slow_2"}.issubset(set(parameters.parameters["name"])):
    parameters.define_constraint("k_slow_2", "<", "k_slow_1")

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

# Parameter subset to calibrate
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
    # "precip_corr_factor",
    # "precip_gradient",
]


# =============================================================================
# 12) OBJECTIVE SETUP
# =============================================================================
def log_kge(sim, obs_arr):
    sim = np.maximum(sim, 1e-5)
    obs_arr = np.maximum(obs_arr, 1e-5)
    return he.kge_2012(np.log(sim), np.log(obs_arr))


if OBJECTIVE == "kge_2012":
    obj_func = "kge_2012"
    invert = False
    best_idx_fn = spotpy.analyser.get_maxlikeindex
elif OBJECTIVE == "nse":
    obj_func = "nse"
    invert = False
    best_idx_fn = spotpy.analyser.get_maxlikeindex
elif OBJECTIVE == "log_kge":
    obj_func = log_kge
    invert = True
    best_idx_fn = spotpy.analyser.get_minlikeindex
else:
    raise ValueError("OBJECTIVE must be one of: 'kge_2012', 'nse', 'log_kge'.")


# =============================================================================
# 13) SPOTPY CALIBRATION
# =============================================================================
socont_for_calib = build_model(cal_start, cal_end, record_all=False)

spot_setup = hb.SpotpySetup(
    socont_for_calib,
    parameters,
    forcing,
    obs_cal,
    warmup=WARMUP_DAYS,
    obj_func=obj_func,
    invert_obj_func=invert,
)

# =============================================================================
# TRACK BEST PARAMS IN-MEMORY (so we don't rely on spotpy CSV being complete)
# =============================================================================
spot_setup._best_like_seen = -np.inf
spot_setup._best_vector_seen = None
spot_setup._last_vector = None

# Wrap simulation to capture the current parameter vector
_orig_simulation = spot_setup.simulation
def _simulation_wrapped(vector):
    spot_setup._last_vector = np.array(vector, dtype=float)
    return _orig_simulation(vector)

spot_setup.simulation = _simulation_wrapped

# Wrap objectivefunction to store best vector whenever objective improves
_orig_objective = spot_setup.objectivefunction
def _objective_wrapped(simulation, evaluation):
    like = _orig_objective(simulation, evaluation)

    # Spotpy objective can be array-like depending on setup; force scalar safely
    try:
        like_scalar = float(np.asarray(like).squeeze())
    except Exception:
        like_scalar = float(like)

    if like_scalar > spot_setup._best_like_seen:
        spot_setup._best_like_seen = like_scalar
        spot_setup._best_vector_seen = spot_setup._last_vector.copy()

    return like

spot_setup.objectivefunction = _objective_wrapped




DB_BASENAME = WORKING_DIR / f"spotpy_{CATCHMENT_NAME}_{OBJECTIVE}_{SAMPLER}_{run_timestamp}"
DB_BASENAME_STR = str(DB_BASENAME)
print(f"\n[Spotpy] Database basename: {DB_BASENAME_STR}.csv")

if SAMPLER == "sceua":
    sampler = spotpy.algorithms.sceua(spot_setup, dbformat="csv", dbname=DB_BASENAME_STR)
elif SAMPLER == "mc":
    sampler = spotpy.algorithms.mc(spot_setup, dbformat="csv", dbname=DB_BASENAME_STR)
elif SAMPLER == "lhs":
    sampler = spotpy.algorithms.lhs(spot_setup, dbformat="csv", dbname=DB_BASENAME_STR)
elif SAMPLER == "demcz":
    sampler = spotpy.algorithms.demcz(spot_setup, dbformat="csv", dbname=DB_BASENAME_STR)
else:
    raise ValueError("SAMPLER must be one of: 'sceua', 'mc', 'lhs', 'demcz'.")

if SAMPLER == "sceua" and not invert:
    sampler.optimization_direction = "maximize"

sampler.sample(N_ITER)

# =============================================================================
# EXTRACT BEST PARAMS FROM IN-MEMORY TRACKER (authoritative)
# =============================================================================
if spot_setup._best_vector_seen is None:
    raise RuntimeError("No best parameter vector tracked.")

# In HydroBricks SpotpySetup, the vector order corresponds to parameters.allow_changing
par_names = list(parameters.allow_changing)

if len(par_names) != len(spot_setup._best_vector_seen):
    raise RuntimeError(
        f"Length mismatch: allow_changing has {len(par_names)} names, "
        f"but tracked vector has {len(spot_setup._best_vector_seen)} values."
    )

best_params = {k: float(v) for k, v in zip(par_names, spot_setup._best_vector_seen)}

print("\n[Best from in-memory tracker]")
print(f"Best objective seen: {spot_setup._best_like_seen:.6f}")
for k, v in best_params.items():
    print(f"  {k}: {v}")

parameters.set_values(best_params, check_range=False)






# =============================================================================
# 15) RE-RUN WITH BEST PARAMETERS (cal + val) + metrics
# =============================================================================
def run_period(start, end, save_results=False):
    """
    Run model for [start, end]. If save_results=True:
    - dump to WORKING_DIR/results.nc
    - copy to a unique results_val_XX.nc
    """
    m = build_model(start, end, record_all=True)
    m.run(parameters=parameters, forcing=forcing)

    out_nc = None
    if save_results:
        m.dump_outputs(str(WORKING_DIR))
        src_nc = WORKING_DIR / "results.nc"

        i = 1
        while True:
            cand = WORKING_DIR / f"results_val_{i:02d}.nc"
            if not cand.exists():
                out_nc = cand
                break
            i += 1

        shutil.copy(src_nc, out_nc)
        print(f"[Validation] Saved NetCDF: {out_nc}")

    return m.get_outlet_discharge(), out_nc


sim_cal, _ = run_period(cal_start, cal_end, save_results=False)
sim_val, val_results_nc = run_period(val_start, val_end, save_results=True)

obs_cal_series = pd.Series(obs_cal.data[0], index=pd.to_datetime(obs_cal.time))
sim_cal_series = pd.Series(sim_cal, index=pd.to_datetime(obs_cal.time))

obs_val_series = pd.Series(obs_val.data[0], index=pd.to_datetime(obs_val.time))
sim_val_series = pd.Series(sim_val, index=pd.to_datetime(obs_val.time))

# Warm-up trimming only for calibration metrics
obs_cal_trim = obs_cal_series.iloc[WARMUP_DAYS:]
sim_cal_trim = sim_cal_series.iloc[WARMUP_DAYS:]

kge_cal = he.kge_2012(sim_cal_trim.values, obs_cal_trim.values)
nse_cal = he.nse(sim_cal_trim.values, obs_cal_trim.values)
kge_val = he.kge_2012(sim_val_series.values, obs_val_series.values)
nse_val = he.nse(sim_val_series.values, obs_val_series.values)

print("\n==== Performance Report ====")
print(f"Calibration : {cal_start.date()} → {cal_end.date()} | KGE={kge_cal:.3f}, NSE={nse_cal:.3f}")
print(f"Validation  : {val_start.date()} → {val_end.date()} | KGE={kge_val:.3f}, NSE={nse_val:.3f}")


# =============================================================================
# 16) PLOTS (shown; not saved)
# =============================================================================
# Forcing vars assumed: p, t (as in your current script)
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


def plot_hydrograph(obs_df, sim_df, precip_vals, temp_vals, title):
    fig, ax1 = plt.subplots(figsize=(12, 6))

    ax1.plot(obs_df.index, obs_df.values, "k-", label="Observed")
    ax1.plot(sim_df.index, sim_df.values, "r--", label="Simulated")
    ax1.set_ylabel("Discharge [mm/day]")
    ax1.set_xlabel("Time")
    ax1.grid(True, linestyle="dotted")
    ax1.legend(loc="upper left")

    ax2 = ax1.twinx()
    ax2.bar(obs_df.index, -precip_vals, width=1, alpha=0.3)
    ax2.set_ylabel("Precipitation [mm/day]")
    ax2.set_ylim(bottom=-np.max(precip_vals), top=0)

    ax3 = ax1.twinx()
    ax3.spines["right"].set_position(("axes", 1.1))
    ax3.plot(obs_df.index, temp_vals, label="Temperature")
    ax3.set_ylabel("Temperature [°C]")
    ax3.tick_params(axis="y")

    plt.title(title)
    plt.tight_layout()
    plt.show()
    plt.close(fig)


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


# =============================================================================
# 17) WATER BALANCE (mm only; warm-up removed) (shown; not saved)
# =============================================================================
obs_full_series = pd.Series(obs_run.data[0], index=pd.to_datetime(obs_run.time))
sim_full = np.concatenate([sim_cal, sim_val])
sim_full_series = pd.Series(sim_full, index=pd.to_datetime(obs_run.time))

precip_post_wu = precip_series.iloc[WARMUP_DAYS:]
obs_post_wu = obs_full_series.iloc[WARMUP_DAYS:]
sim_post_wu = sim_full_series.iloc[WARMUP_DAYS:]

total_precip = precip_post_wu.sum()
total_obs = obs_post_wu.sum()
total_sim = sim_post_wu.sum()

print("\n=== Water Balance After Warm-up (RUN window; mm) ===")
print(f"Total precipitation input: {total_precip:.1f} mm")
print(f"Total observed discharge : {total_obs:.1f} mm")
print(f"Total simulated discharge: {total_sim:.1f} mm")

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
plt.show()
plt.close(fig)


# =============================================================================
# 18) FLOW DURATION CURVES (shown; not saved)
# =============================================================================
def plot_fdc(obs_arr, sim_arr, title):
    obs_sorted = np.sort(obs_arr)[::-1]
    sim_sorted = np.sort(sim_arr)[::-1]
    p = np.arange(1, len(obs_arr) + 1) / len(obs_arr) * 100

    fig = plt.figure(figsize=(6, 4))
    plt.plot(p, obs_sorted, label="Obs")
    plt.plot(p, sim_sorted, label="Sim")
    plt.xlabel("Exceedance probability [%]")
    plt.ylabel("Discharge [mm/day]")
    plt.title(title)
    plt.legend()
    plt.grid(True, linestyle=":")
    plt.tight_layout()
    plt.show()
    plt.close(fig)


plot_fdc(obs_cal_trim.values, sim_cal_trim.values, "Calibration FDC")
plot_fdc(obs_val_series.values, sim_val_series.values, "Validation FDC")


# =============================================================================
# 19) SAVE PARAMETER SET (requested directory)
# =============================================================================
# Pick a score tag from calibration metric (x1000 for readability)
if OBJECTIVE == "kge_2012":
    score = kge_cal
    score_tag = f"kge_{int(round(score * 1000))}"
elif OBJECTIVE == "nse":
    score = nse_cal
    score_tag = f"nse_{int(round(score * 1000))}"
else:
    score = kge_cal
    score_tag = f"obj_{int(round(score * 1000))}"

param_file = PARAM_OUT_DIR / f"parameters_{CATCHMENT_NAME}_{score_tag}_{OBJECTIVE}_{SAMPLER}_{run_timestamp}.txt"

with open(param_file, "w", encoding="utf-8") as f:
    f.write(f"# Project: KWO_Hydrobricks\n")
    f.write(f"# Catchment: {CATCHMENT_NAME}\n")
    f.write(f"# Timestamp: {run_timestamp}\n")
    f.write(f"# Objective: {OBJECTIVE}\n")
    f.write(f"# Sampler:   {SAMPLER}\n")
    f.write(f"# Iter:      {N_ITER}\n\n")

    f.write("# Best parameter set (base names)\n")
    for par_name in parameters.allow_changing:
        if par_name in best_params:
            f.write(f"{par_name} = {best_params[par_name]:.6f}\n")

    f.write("\n# Performance metrics\n")
    f.write(f"KGE_calibration = {kge_cal:.3f}\n")
    f.write(f"NSE_calibration = {nse_cal:.3f}\n")
    f.write(f"KGE_validation  = {kge_val:.3f}\n")
    f.write(f"NSE_validation  = {nse_val:.3f}\n")

print(f"\n✅ Parameter set saved to: {param_file}")
if val_results_nc is not None:
    print(f"✅ Validation NetCDF saved as: {val_results_nc}")
