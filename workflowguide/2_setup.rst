2. Setup
========

This chapter explains how to download the repository, set up the required
Python environment, and prepare your local system to run the HydroBricks-based
workflow contained in this repository.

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

1. Downloading the repository from GitHub
2. Opening a Conda-enabled command line
3. Navigating to the repository root directory
4. Creating the Conda environment
5. Activating the environment
6. (Optional) Launching Spyder or another IDE

After completing these steps, you are ready to run the preprocessing,
calibration, and analysis scripts contained in this repository.


Prerequisites
-------------

The following software must be installed before continuing:

- Conda (Anaconda or Miniconda)
- Git (only required if cloning the repository)

No system-wide Python installation is required.


Downloading the repository
--------------------------

First, download the repository to your local computer. You can do this in one of
two ways.

**Option 1: Download as ZIP**

1. Open the following URL in your browser:

   https://github.com/MilesThomi/Hydrobricks-getting-started

2. Click **Code** → **Download ZIP**
3. Extract the ZIP archive to a location of your choice, for example::

      C:\Hydrobricks-getting-started

**Option 2: Clone via Git**

If Git is installed, you can clone the repository using the command line.

Open a terminal (or Anaconda Prompt) and run:

::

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

After downloading the repository, navigate to the folder that contains the file
``hydrobricks_env.yml``.

For example, if the repository is located at ``C:\Hydrobricks-getting-started``,
run:

::

   cd C:\Hydrobricks-getting-started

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

- the repository has been downloaded
- the ``hydrobricks_env`` environment is activated
- commands are executed from the repository root
