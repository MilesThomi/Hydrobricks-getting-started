7. Results
==========

This chapter provides a concise overview of **all outputs produced by the workflow**.
Results are generated during both the **calibration** and **analysis** steps and are
written to clearly defined locations within the repository.

Only the purpose and location of outputs are documented here; methodological details
are described in the corresponding workflow chapters.


Calibration outputs
-------------------

Calibration produces **parameter sets**, **NetCDF result files**, and **diagnostic plots**.

Exported parameter sets
~~~~~~~~~~~~~~~~~~~~~~~

The main output of the calibration step is an exported parameter set representing the
best-performing model configuration.

Location::

    parameter_sets/

Naming pattern::

    parameters_<catchment>_<scoretag>_<objective>_<sampler>_<timestamp>.txt

Each file contains the calibrated parameter values together with basic metadata and
performance metrics. These parameter files are used directly by the analysis scripts.


SpotPy databases
~~~~~~~~~~~~~~~~

The full parameter sampling history generated during calibration is stored as a CSV file.

Location::

    data/<catchment>/working_dir/

Naming pattern::

    spotpy_<catchment>_<objective>_<sampler>_<timestamp>.csv

These files are primarily intended for inspection and diagnostic purposes.


Validation NetCDF files
~~~~~~~~~~~~~~~~~~~~~~~

After calibration, the model is re-run with the best parameter set and the validation
results are exported as NetCDF files.

Location::

    data/<catchment>/working_dir/

Naming pattern::

    results_val_XX.nc

Multiple validation runs can coexist; numbering prevents overwriting.


Analysis outputs
----------------

Analysis scripts use fixed parameter sets and produce **NetCDF outputs**, **CSV exports**
and **diagnostic plots**.


Analysis NetCDF files
~~~~~~~~~~~~~~~~~~~~~

Several analysis scripts export full model results as NetCDF files.

Location::

    data/<catchment>/working_dir/

Naming pattern::

    results_analysis_<catchment>_<timestamp>.nc

These files contain simulated discharge and, depending on script settings, internal
model states for the analysed period.


CSV exports
~~~~~~~~~~~

Some analysis scripts export simulated discharge directly as CSV files.  
Observed discharge data, if available, are not required for these exports.

Location::

    data/<catchment>/working_dir/

Daily discharge time series::

    discharge_sim_daily_<catchment>_<timestamp>.csv

Monthly climatology::

    discharge_sim_monthlyclim_<catchment>_<timestamp>.csv

The CSV files provide simulated discharge in both mm day⁻¹ and m³ s⁻¹ and are intended
for downstream analysis and external applications.


Plots
-----

All calibration and analysis scripts generate a consistent set of diagnostic plots
(e.g. hydrographs, regime plots, water-balance summaries, flow-duration curves).

By default, plots are displayed interactively.  
The plotting routines are structured such that figures can be stored to disk with
minimal adaptation if required.


Summary
-------

All results are stored either in::

    data/<catchment>/working_dir/

or::

    parameter_sets_and_results/

This structure ensures a clear separation between input data, calibrated parameters
and analysis results while keeping all outputs fully reproducible.
