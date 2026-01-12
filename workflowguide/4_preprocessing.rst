4. Preprocessing
================

This section describes the preprocessing steps required to generate all model-ready inputs
from the raw data described in Section 3.  
All preprocessing is performed by executing Python scripts located in ``python_scripts/preprocessing/``.

Each script operates on **one catchment at a time**. The target catchment is selected by
setting the variable ``CATCHMENT_NAME`` at the top of each script.

Overview of Preprocessing Steps
-------------------------------

The preprocessing consists of two mandatory steps, which must be executed in the following order:

1. Creation of hydrological units (elevation bands) including radiation and land cover
2. Creation of spatially distributed forcing data (precipitation, temperature, PET)

Both steps write their outputs to the catchment-specific ``working_dir/`` folder.

Step 1 — Create Hydrological Units
----------------------------------

**Script**

- ``preprocessing_elevationbands.py``

**Purpose**

This script creates the hydrological units (HUs) used by the model.  
Elevation bands are generated based on elevation and potential radiation, and land-cover
fractions (glacier vs. ground) are assigned to each unit.

**Required inputs**

From the catchment folder:

- Catchment outline shapefile
- DEM (``dem.tif``)
- Glacier outline shapefile (mandatory)
- Debris outline shapefile (optional)

**What the script does**

- Extracts elevation data from the DEM
- Computes slope and potential daily solar radiation
- Discretizes the catchment into elevation–radiation bands
- Computes glacier and ground area fractions per hydrological unit

**Outputs**

Written to ``data/<catchment>/working_dir/``:

- ``elevation_bands.csv``  
  Hydrological unit definition including area, elevation, slope, radiation, latitude/longitude,
  glacier area and ground area.
- ``unit_ids.tif``  
  Raster linking each grid cell to a hydrological unit ID.
- ``daily_potential_radiation.nc``  
  Daily potential radiation time series used for radiation-enhanced melt modelling.

**Execution**

From the project root (with the conda environment activated):

.. code-block:: bash

    python python_scripts/preprocessing/preprocessing_elevationbands.py


Step 2 — Create Forcing Data
----------------------------

**Script**

- ``preprocessing_forcing.py``

**Purpose**

This script generates the model forcing data by spatially aggregating gridded climate datasets
to the previously created hydrological units.

**Required inputs**

From ``working_dir/`` (created in Step 1):

- ``elevation_bands.csv``
- ``unit_ids.tif``

From the general data folder:

- RhiresD precipitation NetCDF files
- TabsD temperature NetCDF files

**What the script does**

- Spatializes precipitation from RhiresD to hydrological units
- Spatializes temperature from TabsD to hydrological units
- Computes potential evapotranspiration (PET) using the Hamon method
- Combines all forcing variables into a single NetCDF file

**Outputs**

Written to ``data/<catchment>/working_dir/``:

- ``forcing.nc``  
  NetCDF file containing precipitation, temperature and PET time series for each hydrological unit.

**Execution**

From the project root (with the conda environment activated):

.. code-block:: bash

    python python_scripts/preprocessing/preprocessing_forcing.py


After Preprocessing
-------------------

Once both preprocessing steps are completed successfully, the catchment folder contains all
inputs required for model calibration or simulation.
