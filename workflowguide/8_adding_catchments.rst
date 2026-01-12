8. Adding a new catchment
========================

This chapter documents the **non-redundant, catchment-specific steps** required to add a new
catchment to the repository. The general preprocessing, forcing generation, calibration, and
analysis workflows are described in the previous chapters and are not repeated here.

The key requirement when adding a catchment is to follow the repository’s **fixed folder and
naming conventions**. The preprocessing scripts intentionally rely on predictable relative
paths so that catchments can be added without modifying core logic.


Add the catchment folder and required spatial inputs
----------------------------------------------------

Create a new catchment folder under ``data/``::

    data/<catchment>/

The folder name ``<catchment>`` must be used **verbatim** as ``CATCHMENT_NAME`` in the
preprocessing scripts.

Minimum required inputs inside the catchment folder (same naming as used throughout the repo):

- ``data/<catchment>/outline.shp``
- ``data/<catchment>/dem.tif``
- ``data/<catchment>/glacier/`` (subfolder)
  - glacier ice outline shapefile (required)
  - debris outline shapefile (optional)

The preprocessing outputs are written automatically to::

    data/<catchment>/working_dir/


Coordinate reference system requirements
----------------------------------------

All spatial inputs must be provided in **Swiss LV95 (EPSG:2056)**. This is required to ensure
consistent overlay operations during preprocessing and compatibility with the MeteoSwiss forcing
grid used for spatialisation.


MeteoSwiss forcing data: repository structure and naming are fixed
------------------------------------------------------------------

The forcing preprocessing script reads MeteoSwiss data from a **region folder** under
``data/meteo/``:

- the region is selected by ``METEO_REGION``
- the expected subfolder names under the region are **fixed**
- the expected NetCDF file naming pattern is **fixed**

The required Meteo folder layout is therefore::

    data/meteo/<METEO_REGION>/
    ├─ RhiresD_v2.0_swiss.lv95/
    │  └─ RhiresD_ch01h.swiss.lv95_*.nc
    └─ TabsD_v2.0_swiss.lv95/
       └─ TabsD_ch01r.swiss.lv95_*.nc

Important:
- The subfolder names must be exactly ``RhiresD_v2.0_swiss.lv95`` and ``TabsD_v2.0_swiss.lv95``.
  The forcing script constructs these paths explicitly (``METEO_DIR / "RhiresD_v2.0_swiss.lv95"`` and
  ``METEO_DIR / "TabsD_v2.0_swiss.lv95"``). If the names differ, the script will fail its sanity checks.

- The NetCDF filenames must match the glob patterns used by the script:
  ``RhiresD_ch01h.swiss.lv95_*.nc`` and ``TabsD_ch01r.swiss.lv95_*.nc``.

  Example filenames that match this convention are:
  ``RhiresD_ch01h.swiss.lv95_198001010000_198012310000.nc`` and
  ``TabsD_ch01r.swiss.lv95_198001010000_198012310000.nc``.

- The script assumes LV95 coordinates and dimensions named ``E`` and ``N`` (see ``DIM_X``, ``DIM_Y``),
  and uses the MeteoSwiss variable names ``RhiresD`` and ``TabsD`` when spatialising gridded fields.


When is a new Meteo region required?
------------------------------------

A new Meteo region folder under ``data/meteo/`` is only required if the new catchment lies
outside the spatial coverage of the MeteoSwiss forcing dataset already stored in the repository.

If the new catchment is fully covered by the existing Meteo region, the same forcing data
can be reused without modification.


Check whether your new catchment is covered by the existing Meteo domain
------------------------------------------------------------------------

The repository includes a shapefile representing the spatial extent of the currently stored
RhiresD/TabsD forcing domain (LV95). Use this file to verify coverage by overlaying it with
your catchment outline in a GIS.

Current extent shapefile (as provided with the repository)::

    data/meteo/<METEO_REGION>/
    └─ rhires_tabs_extent_lv95/
       └─ rhires_grid_extent_lv95.shp

If your catchment polygon lies fully within this extent, reuse the existing Meteo region and do
not download or reorganise Meteo data.


Add a new Meteo region (only if required)
-----------------------------------------

If the catchment is not covered by the existing Meteo domain, add a new region folder under
``data/meteo/``:

1. Create the region folder::

       data/meteo/<NEW_METEO_REGION>/

2. Inside that region folder, create the **two required subfolders** (names must match exactly)::

       data/meteo/<NEW_METEO_REGION>/RhiresD_v2.0_swiss.lv95/
       data/meteo/<NEW_METEO_REGION>/TabsD_v2.0_swiss.lv95/

3. Download MeteoSwiss NetCDF files (RhiresD and TabsD) and place them into the corresponding
   folders. Ensure that filenames follow the required naming pattern so they match the script
   glob patterns (see above).

4. In the forcing preprocessing script, set::

       METEO_REGION = "<NEW_METEO_REGION>"

No other changes to the forcing preprocessing logic are required as long as the folder structure
and file naming conventions are respected.


Script settings to update when adding a catchment
-------------------------------------------------

Only the following user settings are expected to change when introducing a new catchment:

- ``CATCHMENT_NAME`` (must match the catchment folder name under ``data/``)
- glacier shapefile names in the catchment ``glacier/`` folder (if the scripts reference specific
  filenames)
- ``METEO_REGION`` (only if the catchment is outside the existing Meteo coverage and you created
  a new Meteo region under ``data/meteo/``)
