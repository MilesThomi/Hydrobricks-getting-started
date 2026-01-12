3. Input Data
=============

The following raw input data must be provided for each catchment before any preprocessing or modeling
can occur. Each catchment has its own folder under ``data/``, named according to the catchment
identifier (e.g., ``ch_rhone``).

The repository currently includes a single reference catchment (``ch_rhone``), but the input
requirements described below apply identically when adding further catchments.


Required Inputs per Catchment
-----------------------------

**1. Catchment Outline — Shapefile**

- Must define the boundary of the hydrological catchment.
- Files must include: ``.shp``, ``.shx``, ``.dbf``, ``.prj`` (others optional).
- Must be placed directly in the catchment folder.

**2. DEM — GeoTIFF (``.tif``)**

- Must be clipped to the catchment outline.
- Resolution must not be finer than **5 m** (computational efficiency).
- File: ``dem.tif`` in the catchment folder.
- Source: SwissALTI3D or equivalent.

**3. Glacier Outline and Debris Outline — Shapefiles**

- Must be clipped to the catchment outline.
- Must be placed in a subfolder ``glacier/`` within the catchment folder.
- Typical files:
  ``sgi_2016_glacier.shp`` and ``sgi_2016_debris.shp`` with corresponding
  ``.shx``, ``.dbf``, ``.prj``, etc.
- Source: GLAMOS.

**4. Discharge — CSV (calibration only)**

- Daily discharge time series.
- Required **only if the catchment is used for model calibration or validation**.
- Not required when applying an existing parameter set to an ungauged catchment.
- File must be formatted according to model input requirements.
- The required format can be checked by opening an example discharge file provided with the repository
  (e.g. the discharge file in the ``ch_rhone`` catchment folder).
- File: ``discharge.csv`` in the catchment folder.
- Source: catchment-dependent (e.g. FOEN, hydropower operator).


Required General Climate Datasets
---------------------------------

MeteoSwiss gridded forcing data is stored **centrally** under ``data/meteo/`` and is reused across
catchments. The forcing preprocessing selects a **region folder** (configured by ``METEO_REGION`` in
the forcing preprocessing script), and expects **fixed** subfolder names and NetCDF naming patterns.

**1. RhiresD — NetCDF (``.nc``)**

- Daily precipitation data (MeteoSwiss RhiresD).
- Location (fixed subfolder name):

  ``data/meteo/<METEO_REGION>/RhiresD_v2.0_swiss.lv95/``

- Files are expected as multiple NetCDF tiles/time-slices and must match the forcing script glob:

  ``RhiresD_ch01h.swiss.lv95_*.nc``

**2. TabsD — NetCDF (``.nc``)**

- Daily temperature data (MeteoSwiss TabsD).
- Location (fixed subfolder name):

  ``data/meteo/<METEO_REGION>/TabsD_v2.0_swiss.lv95/``

- Files are expected as multiple NetCDF tiles/time-slices and must match the forcing script glob:

  ``TabsD_ch01r.swiss.lv95_*.nc``


Folder Structure Example
------------------------

.. code-block:: text

    data/
    ├── ch_rhone/
    │   ├── dem.tif
    │   ├── discharge.csv
    │   ├── outline.shp/.shx/.dbf/.prj
    │   └── glacier/
    │       ├── sgi_2016_glacier.shp/.shx/.dbf/.prj ...
    │       └── sgi_2016_debris.shp/.shx/.dbf/.prj ...
    └── meteo/
        └── <METEO_REGION>/
            ├── RhiresD_v2.0_swiss.lv95/
            │   └── RhiresD_ch01h.swiss.lv95_*.nc
            └── TabsD_v2.0_swiss.lv95/
                └── TabsD_ch01r.swiss.lv95_*.nc
