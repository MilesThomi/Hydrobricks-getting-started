Model Notes (current repository)
================================

Purpose
-------
This document is an extendable notebook capturing critical model configuration choices,
parameter-interface assumptions, and known limitations. It is intended to support
transparency and future improvements (next model generations / contributors).


Critical implementation choices & limitations
--------------------------------------------

Quick-flow formulation (surface runoff / fast response)
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
The HydroBricks ``Socont`` model provides alternative quick-flow formulations via the
``surface_runoff`` option in the model constructor.

Available options (HydroBricks 0.7.6)
""""""""""""""""""""""""""""""""""""
- ``surface_runoff="linear_storage"``
  Linear storage formulation for quick flow.

- ``surface_runoff="socont_runoff"``
  SOCONT-style quick runoff formulation.

Repository status
"""""""""""""""""
The repository supports switching the quick-flow formulation by changing a single line in
the ``models.Socont(...)`` constructor (see calibration and analysis scripts). However, the
switch is **not plug-and-play** because this repository defines *external parameter names*
explicitly in the scripts (``parameters.allow_changing``) and expects parameter files to
contain the same names.

As a consequence, switching ``surface_runoff`` requires aligning three elements:
- the model option ``surface_runoff=...``,
- the parameter subset in ``parameters.allow_changing``,
- the exported / loaded parameter files.


Radiation & topography
^^^^^^^^^^^^^^^^^^^^^^
- Topographic shadow casting from surrounding terrain is currently not applied in preprocessing.
- This may reduce realism in steep terrain and limit spatial differentiation of melt.
- Improvement: enable shadow casting in radiation preprocessing and quantify sensitivity.

Glacier evolution
^^^^^^^^^^^^^^^^^
- Glacier geometry is treated as static during historical calibration/validation runs.
- Improvement: enable glacier evolution already during calibration and/or constrain melt
  using independent mass-balance information.

Known performance limitations
------------------------------
- Underestimation of very low winter discharge.
- Moderate reproduction of peak flows and flood characteristics (daily time step limitation).
- Seasonal bias during late summer and autumn, with a tendency to overestimate September–November flows.

Improvement backlog (ideas)
---------------------------
- Implement / activate topographic shadow casting in radiation preprocessing.
- Revisit storage/routing structure to improve winter baseflow and late-season recession behaviour.
- Extend evaluation beyond discharge (snow storage, melt contribution diagnostics, internal states).
- Document and compare the impact of quick-flow formulation choice (linear_storage vs socont_runoff)
  on calibration performance and parameter identifiability.
