2. Setup
========

This chapter explains how to download the repository, set up the required
Python environment, and prepare your local system to run the HydroBricks-based
workflow contained in this repository.

This setup description is intended as a **practical reference implementation**
for users who are not familiar with Python environments and repository-based
workflows. Experienced users are free to adapt the installation procedure
(e.g. alternative environment managers or existing Git setups) as long as the
required dependencies and repository structure are respected.

The repository is available at:

https://github.com/MilesThomi/Hydrobricks-getting-started

The setup is based on a Conda environment defined in a YAML file and is designed
to be fully reproducible across systems.


Overview
--------

This project uses a predefined Conda environment file called
``hydrobricks_env.yml``. The file is located in the **root directory of the
repository** and defines all required Python packages and versions needed to run
the HydroBricks-based workflow.

The setup consists of the following main steps:

1. Installing required external tools (Conda and Git)
2. Enabling Git Large File Storage (Git LFS)
3. Navigating to a local target directory
4. Cloning the repository from GitHub
5. Opening a Conda-enabled command line
6. Navigating to the repository root directory
7. Creating the Conda environment
8. Activating the environment
9. (Optional) Launching Spyder or another IDE

After completing these steps, you are ready to run the preprocessing,
calibration, and analysis scripts contained in this repository.


Prerequisites
-------------

The following software must be installed before continuing:

- **Conda** (Anaconda or Miniconda)
- **Git**

No system-wide Python installation is required.


Installing required tools
-------------------------

**Conda**

Download and install either Anaconda or Miniconda from:

https://www.anaconda.com/download

**Git**

Download and install Git from:

https://git-scm.com/downloads


Enable Git Large File Storage (Git LFS)
--------------------------------------

This repository contains large NetCDF files (e.g. forcing data and radiation
fields) that are managed using Git Large File Storage (LFS).

After Git has been installed, enable Git LFS **once** by opening a terminal
(Command Prompt or Anaconda Prompt) and running:

::

   git lfs install

No further Git LFS configuration is required. Large files will now be handled
automatically when cloning or pulling the repository.


Choosing a local installation path
----------------------------------

On Windows systems, very long file paths can cause problems when working with
large scientific datasets and NetCDF files.

It is therefore **strongly recommended** to clone the repository into a
directory with a **short path**, for example::

   C:\Hydrobricks-getting-started\
   C:\test_folder_for_repo\

Avoid deeply nested locations such as synced cloud folders or long user
directory paths.


Downloading the repository
--------------------------

The repository should be obtained by **cloning with Git**. This ensures that all
files, including large Git LFS–managed datasets, are retrieved correctly.

Open a terminal (or Anaconda Prompt), navigate to the directory where you want
to place the repository, and run::

   cd path/to/your/target/folder

For example::

   cd C:\

Then clone the repository using::

   git clone https://github.com/MilesThomi/Hydrobricks-getting-started.git

This creates a local folder named ``Hydrobricks-getting-started`` containing the
full project.


Opening a Conda-enabled command line
------------------------------------

All setup commands below must be executed in a terminal that supports
``conda`` commands.

On **Windows**, this is the **Anaconda Prompt**:

1. Open the Start menu
2. Search for **Anaconda Prompt**
3. Open it

All ``conda`` commands shown in the following sections should be typed into this
Anaconda Prompt window and confirmed with Enter.


Navigating to the repository root
---------------------------------

All commands below must be executed from the **repository root directory**.

After cloning the repository, navigate to the folder that contains the file
``hydrobricks_env.yml``.

For example::

   cd path/to/your/target/folder/Hydrobricks-getting-started

You can verify that you are in the correct directory by checking that the file
``hydrobricks_env.yml`` is present.


Environment definition
----------------------

The required Python environment is defined in the file::

   setup/hydrobricks_env.yml

This file fully specifies the Python version and all required dependencies for
this project.


Create the Conda environment
----------------------------

From the repository root, create the environment using:

::

   conda env create -f setup/hydrobricks_env.yml

This command creates a Conda environment named::

   hydrobricks_env

as defined in the YAML file. The installation may take several minutes.


Activate the environment
------------------------

Activate the environment with:

::

   conda activate hydrobricks_env

All subsequent commands and scripts must be executed with this environment
activated.


Launching Spyder (optional)
---------------------------

Spyder is included for convenience as a lightweight graphical development
environment, but it is **not required** to run any scripts in this repository.

If you wish to use Spyder, start it **from the activated environment**:

::

   conda activate hydrobricks_env
   spyder

This guarantees that Spyder uses the correct Python interpreter and has access to
all required packages.

Once Spyder is open, set the working directory (top right corner) to the root of
the repository, for example::

   C:\Hydrobricks-getting-started

This ensures that all relative paths used in the scripts work correctly.

Starting Spyder from an operating-system launcher is not recommended, as it may
use a different Python environment.


After the setup
---------------

After completing these steps, the setup is finished.

You can now proceed with the preprocessing, calibration, and analysis workflows
described in the following chapters. All further steps assume that:

- the repository has been cloned with Git
- Git LFS has been enabled (``git lfs install``)
- large NetCDF files are present with realistic file sizes
- the ``hydrobricks_env`` environment is activated
- commands are executed from the repository root
