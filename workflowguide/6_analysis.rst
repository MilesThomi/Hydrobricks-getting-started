6. Analysis
===========

This chapter describes the **analysis / evaluation scripts** that run the HydroBricks Socont configuration
(temperature-index melt + land-cover differentiation + HU-mapped radiation) using **fixed parameter sets**.
All scripts assume that the steps in :doc:`4_preprocessing` have been completed and that the catchment
folder contains the required inputs (forcing, hydro-units, outline, etc.).

Where to find the scripts
-------------------------

All analysis scripts live here::

    python_scripts/analysing/

The four scripts covered in this chapter are:

- ``analysis_split_period.py``
- ``analysis_wholeperiod.py``
- ``analysis_ungauged_catchment.py``
- ``export_discharge_csv_wholeperiod.py``


Quick guide: which script to use?
---------------------------------

**1) Standard split-sample evaluation (catchment with discharge observations)**
    Use ``analysis_split_period.py`` when you want a strict **50/50 split** into calibration and validation
    **inside the forcing–observation overlap**.

    - Metrics: **KGE 2012 / NSE**
    - Warm-up: applied **only to calibration metrics/plots** (validation is evaluated on the full validation window)
    - Writes a **validation NetCDF** copy.

**2) Whole-period evaluation (catchment with discharge observations)**
    Use ``analysis_wholeperiod.py`` when you want **one single evaluation** over the full overlap period.

    - Metrics: **KGE 2012 / NSE**
    - Warm-up: applied to **all** metrics and plots
    - Writes an **analysis NetCDF** copy.

**3) Simulation for ungauged catchment (catchment without discharge observations)**
    Use ``analysis_ungauged_catchment.py`` when you want to run the model **without observed discharge**.

    - No efficiency metrics (no obs)
    - Warm-up: applied to exported / plotted results
    - Writes an **analysis NetCDF** copy.

**4) Export simulated discharge CSVs (catchment with or without discharge observations)**
    Use ``export_discharge_csv_wholeperiod.py`` when you want clean **CSV exports** for an ungauged basin.

    - Outputs:
      (i) daily simulated discharge (mm/day and m³/s), post-warm-up
      (ii) monthly climatology (12 months; calendar-month mean across full post-warm-up period), mm/day and m³/s


Common assumptions across scripts
---------------------------------

Folder convention
~~~~~~~~~~~~~~~~~

All scripts follow the repo convention:

- Catchment data::

    data/<catchment>/

- Working directory produced by preprocessing::

    data/<catchment>/working_dir/

- Parameter sets::

    parameter_sets/<parameter_file>.txt


Inputs required (preprocessed)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

For **all four scripts**, the following files are expected:

- ``data/<catchment>/working_dir/elevation_bands.csv``
    Must include at least:

    - ``elevation``
    - ``ground_area``
    - ``glacier_area``

    In the current workflow this file can additionally include columns such as ``slope`` and ``radiation``.

- ``data/<catchment>/working_dir/unit_ids.tif``
- ``data/<catchment>/working_dir/forcing.nc``
    Must contain at least variables ``p`` and ``t`` (and a time dimension).

- ``data/<catchment>/working_dir/daily_potential_radiation.nc``

Additionally:

- For **gauged scripts** (split + wholeperiod):
    - ``data/<catchment>/discharge.csv``

- For **all scripts** (area conversion / outline handling):
    - ``data/<catchment>/outline.shp``

And a parameter file:

- ``parameter_sets/<parameter_file>.txt`` (recommended)
  or an absolute parameter-file path (supported as fallback).


How the scripts handle paths
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

- All scripts are designed to run **inside the repository**.
- Some scripts include a boolean fallback (e.g. ``USE_ABSOLUTE_PATHS = False``) to switch to absolute paths
  if you run the script from a different context.

If a script does not find inputs, first confirm that:

1. preprocessing outputs exist in ``data/<catchment>/working_dir/``
2. the script is executed from within the repo (or the fallback absolute-path mode is configured)


How to run (recommended)
------------------------

From the repository root, run e.g.::

    python python_scripts/analysing/analysis_split_period.py

or::

    python python_scripts/analysing/analysis_wholeperiod.py


Before running: edit the config block
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Each script contains a small **config section** at the top (typically “Section 1”).
At minimum, you usually change:

- ``CATCHMENT_NAME``
- ``WARMUP_DAYS`` (default: 365)
- ``PARAMETER_FILE`` (relative to repo root recommended)

Example (conceptual; edit inside the script)::

    CATCHMENT_NAME = "ch_trift_stein_wenden"
    WARMUP_DAYS = 365
    PARAMETER_FILE = Path("parameter_sets") / "parameters_ch_trift_stein_wenden_Reference_1.txt"


What each script produces
-------------------------

analysis_split_period.py
~~~~~~~~~~~~~~~~~~~~~~~~

Purpose:
    Runs a strict **50/50 calibration/validation split** within the overlap of forcing and observations,
    computes **KGE 2012 / NSE**, produces diagnostic plots, and writes a **validation NetCDF** copy.

Warm-up logic:
    Warm-up is applied to **calibration metrics and calibration plots only**.
    Validation is evaluated on the **full validation window**.

File output:
    - ``data/<catchment>/working_dir/results_validation_<catchment>_<timestamp>.nc``

Console output:
    - run windows (cal/val)
    - KGE/NSE (cal with warm-up removed; val full)
    - an aggregate water-balance summary after warm-up

Plots:
    See “Common plots” below (calibration + validation versions are produced where applicable).


analysis_wholeperiod.py
~~~~~~~~~~~~~~~~~~~~~~~

Purpose:
    Runs the model over the full forcing–observation overlap period, computes **KGE 2012 / NSE**,
    produces diagnostic plots, and writes an **analysis NetCDF** copy.

Warm-up logic:
    Warm-up is applied to **all** metrics and **all** plots (whole analysis is post-warm-up).

File output:
    - ``data/<catchment>/working_dir/results_analysis_<catchment>_<timestamp>.nc``

Console output:
    - a performance report (KGE/NSE) after warm-up
    - an aggregate water-balance summary after warm-up


analysis_ungauged_catchment.py
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Purpose:
    Runs the model for a catchment **without discharge observations**, produces diagnostic plots,
    and writes an **analysis NetCDF** copy.

Warm-up logic:
    Warm-up is applied to plotted / reported results (post-warm-up).

File output:
    - ``data/<catchment>/working_dir/results_analysis_<catchment>_<timestamp>.nc``

Console output:
    - an aggregate water-balance summary after warm-up

Note:
    Since there is no observed discharge, no efficiency metrics are computed.


export_discharge_csv_wholeperiod.py
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Purpose:
    Runs the model for a catchment **without discharge observations** and exports simulated discharge
    to **CSV** for downstream use (postprocessing, hydropower workflows, external tools).

Warm-up logic:
    Everything exported is **post-warm-up**.

CSV outputs:
    - Daily discharge time series (post-warm-up)::

        data/<catchment>/working_dir/discharge_sim_daily_<catchment>_<timestamp>.csv

      Columns:
        - ``date`` (YYYY-MM-DD)
        - ``q_sim_mmday``
        - ``q_sim_m3s``

    - Monthly climatology (12 months; post-warm-up mean by calendar month)::

        data/<catchment>/working_dir/discharge_sim_monthlyclim_<catchment>_<timestamp>.csv

      Columns:
        - ``month`` (1–12)
        - ``month_name`` (Jan–Dec)
        - ``q_sim_mmday_mean``
        - ``q_sim_m3s_mean``


Common plots (shared across scripts)
------------------------------------

All analysis scripts produce a consistent set of plots (displayed by default; not saved unless you add saving).
Exact plot availability depends on whether observations exist (gauged vs. ungauged) and whether a split is used.

Hydrograph (time series)
~~~~~~~~~~~~~~~~~~~~~~~~

- Gauged scripts:
    Observed discharge vs simulated discharge, with precipitation and temperature as additional forcing context.

- Ungauged scripts:
    Simulated discharge, with precipitation and temperature.

Monthly aggregation plots
~~~~~~~~~~~~~~~~~~~~~~~~~

- Monthly mean discharge time series (resampled)
- Monthly mean discharge with percent-difference annotation (gauged scripts)
- Mean monthly difference + mean monthly percent difference (combined, dual axis; gauged scripts)

Regime plot (calendar-month means)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

- Calendar-month mean discharge regime (gauged: obs vs sim; ungauged: sim only)
- Split script produces separate regime plots for calibration and validation windows.

Water balance bar plot
~~~~~~~~~~~~~~~~~~~~~~

- After warm-up, aggregated precipitation input compared to discharge (gauged: obs & sim; ungauged: sim only)

Flow duration curve (FDC)
~~~~~~~~~~~~~~~~~~~~~~~~

- Gauged scripts:
    Observed vs simulated FDC after the relevant trimming (split: cal/val; wholeperiod: after warm-up)
- Ungauged scripts:
    No obs comparison (may be omitted depending on script version)


Notes on reproducibility
------------------------

- Parameter files are parsed as ``name = value`` pairs.
  Scripts only accept keys included in ``parameters.allow_changing`` and ignore anything else.
- The NetCDF outputs are created by calling HydroBricks ``dump_outputs`` and copying the resulting
  ``results.nc`` into a timestamped filename in ``working_dir``.
- Default warm-up is 365 days, consistent with the thesis workflow.
