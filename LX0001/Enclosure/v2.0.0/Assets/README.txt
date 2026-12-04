LX0001 v2.0.0 enclosure mechanical references.

The geometry JSON records terminal dimensions, placements and mounting datums
verified against PCB/v2.0.0/Source/mechanical.json. It records the current PCB
hash. The populated STEP/STL and optional GLB share the export verification
report and retain the original native KiCad handedness.

Manufacturer drawings govern terminal fit. The terminal STEP is a dimensioned
mechanical approximation, not a supplier STEP. Some small-component preview
models are approximate. USB width/height come from the DEALON drawing; the
shell corner radius remains inferred from the visualization model.

The user approved the layout with a single green 4P output. Final case export
requires a layout-approval.json bound to the final PCB hash and matching
populated models. Draft checks run outside the canonical Export folder.
Never substitute v1 reference geometry or fabricate from an unverified draft.
