5. Model Calibration
===================

This section describes the calibration procedure used to estimate model parameters for gauged
catchments. Calibration is performed using a temperature-index melt configuration with land-cover
differentiation (ground and glacier) and radiation forcing mapped to hydrological units.

Calibration is only applicable to catchments for which discharge observations are available
(see Section 3). For ungauged catchments, previously calibrated parameter sets are applied
directly without running a calibration.

Calibration Script
------------------

**Script**

- ``calibration_script.py``

The calibration script performs a full calibration–validation workflow for a single catchment.
The target catchment is selected by setting ``CATCHMENT_NAME`` at the top of the script.

Calibration Configuration
-------------------------

The calibration setup has the following fixed characteristics:

- Temperature-index snow and ice melt formulation
- Two land-cover types: ground and glacier
- Radiation forcing mapped to hydrological units
- One quick-flow and two slow-flow reservoirs
- Strict **50/50 split** between calibration and validation periods
- Fixed warm-up period of **365 days**

The objective function and sampling algorithm are defined in the configuration block at the top
of the script.

Required Inputs
---------------

The following inputs must be available for the selected catchment before running the calibration
script.

From ``data/<catchment>/working_dir/``:

- ``elevation_bands.csv``  
  Must include ``ground_area`` and ``glacier_area`` columns.
- ``unit_ids.tif``
- ``forcing.nc``
- ``daily_potential_radiation.nc``

From ``data/<catchment>/``:

- ``discharge.csv``  
  Required only for calibration and validation.
- Catchment outline shapefile

Calibration Period Definition
-----------------------------

Calibration is performed over the **intersection** of the available forcing data and discharge
observations.

Within this common period:

- The first 50 % of the time series is used for calibration
- The second 50 % is used for validation

The split is applied strictly in chronological order and requires no manual date selection.

Warm-up Handling
----------------

A warm-up period of 365 days is applied consistently:

- During calibration, the warm-up period is handled internally by the Spotpy setup
- For performance metrics, the warm-up period is removed **only from the calibration period**
- Validation metrics are computed over the full validation period without trimming

This ensures consistent treatment of initial conditions across all calibration runs.

Model Parameters
----------------

Calibration estimates a subset of physically interpretable model parameters controlling snow and
ice melt processes, runoff partitioning, and reservoir routing. These parameters cannot be derived
directly from observations and are therefore inferred through numerical optimisation against
observed discharge.

The parameters allowed to vary during calibration are listed below.

Parameter Overview
------------------

.. list-table::
   :widths: 22 20 58
   :header-rows: 1

   * - Process
     - Parameter
     - Description
   * - Snow melt
     - ``melt_factor``
     - Temperature-index factor controlling the sensitivity of snowmelt to air temperature.
   * - Snow melt
     - ``melt_t_snow``
     - Air-temperature threshold above which snowmelt is initiated.
   * - Snow melt
     - ``r_snow``
     - Radiation weighting factor controlling the contribution of potential radiation to snowmelt.
   * - Snow routing
     - ``k_snow``
     - Release coefficient controlling outflow from the snow reservoir.
   * - Ice melt
     - ``melt_t_ice``
     - Air-temperature threshold above which glacier ice melt occurs.
   * - Ice melt
     - ``r_ice``
     - Radiation weighting factor controlling the contribution of potential radiation to ice melt.
   * - Ice routing
     - ``k_ice``
     - Release coefficient controlling outflow from the glacier reservoir.
   * - Runoff partitioning
     - ``A``
     - Partition parameter controlling the split between quick and slow runoff components.
   * - Slow-flow routing
     - ``k_slow_1``
     - Recession coefficient of the upper slow-flow reservoir.
   * - Slow-flow routing
     - ``k_slow_2``
     - Recession coefficient of the deeper slow-flow reservoir.
   * - Slow-flow transfer
     - ``percol``
     - Percolation rate controlling water transfer from the upper to the deeper slow reservoir.
   * - Quick-flow routing
     - ``k_quick``
     - Recession coefficient governing the dynamics of the quick-flow reservoir.

Optional data-related parameters (e.g. precipitation correction or gradient terms) may be
included in the calibration but are disabled by default in the reference workflow.

Calibration Method
------------------

Calibration is performed using the Spotpy framework. The sampling algorithm and objective function
are selected in the script configuration.

Supported objective functions include:

- Kling–Gupta Efficiency (KGE, 2012)
- Nash–Sutcliffe Efficiency (NSE)
- Log-transformed KGE

Supported sampling algorithms include SCE-UA, Monte Carlo sampling, Latin Hypercube Sampling,
and DEMCZ.

Outputs
-------

The calibration script produces the following outputs.

In ``data/<catchment>/working_dir/``:

- Spotpy database file (CSV)
- Validation results NetCDF file (``results_val_XX.nc``)

In ``parameter_sets_and_results/`` at the project root:

- Text file containing the calibrated parameter set
- Associated calibration and validation performance metrics

Plots
-----

During execution, the following diagnostic plots are displayed:

- Calibration hydrograph
- Validation hydrograph
- Water balance (mm)
- Flow duration curve for calibration
- Flow duration curve for validation

Plots are shown interactively and are not written to disk.

Execution
---------

From the project root directory (with the conda environment activated), run:

.. code-block:: bash

    python python_scripts/calibration/calibration_script.py
