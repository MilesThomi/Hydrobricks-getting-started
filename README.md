# HydroBricks – Getting Started

This repository provides a structured, reproducible workflow to set up, calibrate,
and analyse hydrological discharge simulations in alpine catchments using the
**HydroBricks** modelling framework.

It is intended as a **getting-started and reference implementation** for users who
want to apply HydroBricks to glacier-influenced alpine basins and as a template that
can be adapted to additional catchments and study contexts.


## Background and scope

The workflow implemented in this repository is a **simplified and publicly shareable
derivative** of the modelling framework developed in the context of the Master’s thesis:

**Thomi, T. (2025). _Hydrological Modelling of Alpine Catchments in the Context of Hydropower using HydroBricks._**  
Master’s Thesis, University of Bern, conducted in collaboration with  
**Kraftwerke Oberhasli AG (KWO)**.

The original thesis work includes a broader set of catchments and an operational
focus on hydropower applications within the KWO region.  
This repository extracts the **core workflow, scripts, and conventions** into a
minimal setup using a **single reference catchment (Rhone headwaters, Switzerland)**,
allowing new users to understand, run, and extend the HydroBricks-based modelling
approach without requiring access to the full project context.

While originally developed for hydropower-related discharge analysis, the workflow
presented here is **not limited to hydropower applications** and can be used as a
general template for hydrological modelling in alpine, glacier-influenced catchments.


## Model configuration

The implemented model configuration is based on a conceptual hydrological model
with a **radiation-enhanced temperature-index snow and ice melt formulation**
implemented in HydroBricks.

Snow and ice melt are driven by air temperature and enhanced using spatially
distributed potential solar radiation. This allows the model to account for
elevation- and aspect-dependent melt dynamics without relying on a full surface
energy-balance formulation.

The configuration includes:

- temperature-index snow and ice melt enhanced by potential solar radiation  
- explicit differentiation between glacier-covered and ice-free terrain  
- elevation-band–based spatial discretisation  
- conceptual storage and runoff-routing components representing fast and slow
  hydrological responses  

The model structure is designed for discharge modelling in alpine catchments and
supports both **gauged and ungauged** applications.


## Repository structure and documentation

A detailed workflow guide is provided in the `workflowguide/` directory and documents
the complete modelling pipeline implemented in this repository:

1. `1_introduction.rst` – Workflow overview and reading guide  
2. `2_setup.rst` – Environment setup and dependencies  
3. `3_input_data.rst` – Required catchment input data  
4. `4_preprocessing.rst` – Generation of elevation bands and forcing data  
5. `5_calibration.rst` – Parameter calibration and validation  
6. `6_analysis.rst` – Model evaluation, plots, and diagnostics  
7. `7_results.rst` – Overview of generated outputs  
8. `8_adding_catchments.rst` – Extending the workflow to new catchments  

The documentation reflects the structure and behaviour of the scripts contained in
this repository and is intended to be followed directly.



## Requirements

All required dependencies are defined in the Conda environment file  
`hydrobricks_env.yml`.

The workflow was developed and tested with **HydroBricks version 0.7.6**, which is
explicitly pinned in the environment definition to ensure consistent behaviour
across installations.

