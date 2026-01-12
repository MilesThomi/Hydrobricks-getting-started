Introduction
============

Purpose and scope
-----------------

This repository provides a reproducible and well-documented entry point for
hydrological modelling with **HydroBricks** in alpine environments. It is intended to
support new users in understanding how a complete HydroBricks workflow is structured and
executed, from spatial preprocessing and forcing preparation to model calibration,
simulation, and analysis.

The repository is deliberately kept compact and focuses on clarity and transparency rather
than operational completeness. It is designed as a reference implementation that can be
used as a template for setting up HydroBricks-based modelling projects in other alpine
catchments.

Example catchment
-----------------

All workflows implemented in this repository are demonstrated using a single example
catchment, referred to as ``ch_rhone``. This catchment is used purely as a reference case
to illustrate the modelling workflow and does not represent the scope or limits of
HydroBricks applications.

The focus of this repository is therefore **not** the specific hydrological behaviour of
the Rhone catchment itself, but the general modelling concepts, data handling, and workflow
structure required for HydroBricks-based simulations in alpine terrain.

Users are expected to adapt the workflow to their own catchments by replacing the example
inputs while following the same processing logic.

Target audience
---------------

This repository is intended for:

- students and researchers seeking an accessible introduction to HydroBricks,
- users with basic Python knowledge who want to understand how HydroBricks workflows are
  implemented in practice,
- practitioners interested in using conceptual hydrological models for alpine catchments
  with snow and glacier influence.

No prior experience with HydroBricks is assumed, but familiarity with basic hydrological
concepts and Python-based workflows is beneficial.

Workflow philosophy
-------------------

The workflow implemented in this repository follows a transparent and modular structure.
Each processing step is handled by a dedicated script, and intermediate results are stored
explicitly on disk. This allows users to inspect, modify, and rerun individual steps
without ambiguity.

Rather than providing a black-box modelling solution, the repository aims to expose the
logic and assumptions behind each step of the modelling process. This is particularly
important in alpine catchments, where model behaviour is strongly influenced by snow
accumulation, melt processes, elevation effects, and radiation.

Structure of the workflow guide
--------------------------------

The workflow guide is organised to reflect the typical progression of a HydroBricks
project:

1. setup of the Python environment and dependencies,
2. description of required spatial and temporal input data,
3. preprocessing of spatial data into HydroBricks hydro-units,
4. generation of meteorological forcing,
5. model calibration and simulation,
6. analysis and visualisation of results,
7. guidance on adapting the workflow to new catchments.

Users who are primarily interested in running the example catchment can follow the guide
step by step. More advanced users may selectively consult specific sections relevant to
their own projects.

Reproducibility and reuse
-------------------------

All scripts and settings in this repository are version controlled to support full
reproducibility of the example simulations. The repository represents a frozen reference
workflow at the time of publication, while users are encouraged to adapt and extend it for
their own applications.

Although the example catchment and data volume are kept intentionally small, the workflow
is directly transferable to larger and more complex alpine basins.

