# LX0001 v2.0.0 enclosure source

Parametric, two-part PLA enclosure for the LX0001 v2.0.0 PCB with green screw terminals. The base locates the PCB through its mounting holes; the lid captures it without screws. Four internal latches close the case. The BOOT button uses an integral flexible diaphragm. The long outer walls are flat.

The input and output ports expose the horizontal wire-entry faces. The terminal tops remain open for screwdriver access. The USB-C aperture retains the rounded profile and clearance from the DEALON drawing/model. The enclosure is not waterproof.

## Build status

The user approved the layout with a single green 4P output. Final exports use the current populated PCB model and record its hash in the approval and validation reports. Final export refuses a missing or stale PCB model or a missing layout approval. Version 1 remains independent.

The selected terminal height is 8.6mm above the PCB, making the nominal case 15.4mm high with the retained underside clearance. Exact placement and clearances are controlled by `Assets/enclosure-geometry.json` and `Source/parameters.json`; a geometry change requires a fresh collision and slice review.

## Rebuild

Use the CadQuery environment in `.tools/cadquery-venv`. Run from the repository root:

```sh
python LX0001/Enclosure/v2.0.0/Source/enclosure.py --skip-pcb-reference --output /tmp/lx0001-v2-case-draft
```

This produces draft solids only. It must not be sent to a printer as a verified release.

Once the current populated PCB model is supplied, inspect the complete assembly before approval:

```sh
python LX0001/Enclosure/v2.0.0/Source/enclosure.py --draft --output /tmp/lx0001-v2-case-populated-draft
python LX0001/Enclosure/v2.0.0/Source/verify_mechanical.py --case-dir /tmp/lx0001-v2-case-populated-draft
```

This mode still requires matching PCB/model hashes and dimensions. It keeps unapproved exports outside the release folder.

For final exports, first supply the current files in `Assets`:

- `LX0001-assembled.step` and `LX0001-assembled-mm.stl`: the unmodified, populated PCB exports.
- `assembled-export-verification.json`: PCB and model hashes, model completeness, and solid validity.
- `enclosure-geometry.json`: mechanical datums, body bounds, and connector heights.
- `layout-approval.json`: approved PCB hash and the recorded approval context.

Then run:

```sh
python LX0001/Enclosure/v2.0.0/Source/enclosure.py
python LX0001/Enclosure/v2.0.0/Source/prepare_sketchup_reference.py
python LX0001/Enclosure/v2.0.0/Source/verify_mechanical.py
python LX0001/Enclosure/v2.0.0/Source/export_print_3mf.py
python LX0001/Enclosure/v2.0.0/Source/slice_check.py
clang++ -std=c++17 -O2 LX0001/Enclosure/v2.0.0/Source/export_sketchup.cpp -F /Users/emile/Library/Developer/SDKs/SketchUp-2027 -framework SketchUpAPI -Wl,-rpath,/Users/emile/Library/Developer/SDKs/SketchUp-2027 -o /tmp/lx0001-v2-export-sketchup
python LX0001/Enclosure/v2.0.0/Source/export_sketchup_models.py --render
python LX0001/Enclosure/v2.0.0/Source/render_orientation_check.py
python LX0001/Enclosure/v2.0.0/Source/package_case.py
```

All exports are placed in `Export/Case`. Prepare the SketchUp reference before the mechanical audit, which records every reference STL hash. The package step checks the current hashes against the mechanical, slicing, SketchUp and orientation reports.

## Coordinates and printing

Construction uses PCB drawing coordinates: X right, Y down, Z=0 at the nominal PCB top. Constructed case solids are converted once to native KiCad STEP coordinates `(X,-Y,Z)`. The PCB reference receives a Z translation only. The asymmetric mounting-hole axes are checked against the exported base and lid to prevent mirroring regressions.

Print `base.stl` floor down and `lid.stl` outer roof down. PLA, 0.4mm nozzle, 0.1mm layers, supports disabled. `slice_check.py` checks actual toolpaths with the local Bambu Studio reference profile. Choose the real printer/filament before printing; no machine-specific G-code is released.

Physical fit, latch force, fatigue and button actuation still require a test print. The existing membrane is retained, with a longer integral plunger to accommodate the taller terminals.

The full PCB STEP and reference STL are retained for mechanical review. The SketchUp-only PCB viewing mesh removes coincident facets and sub-micron sliver facets that the SDK cannot reliably import. `Validation/sketchup-reference.json` records unchanged bounds, omitted area and a surface-deviation bound below 0.02mm. Facets the SDK would otherwise merge are retained in separate PCB reference subgroups. The SDK-extracted surface is checked in both directions against the full reference STL in `Validation/sketchup-surface.json`, with unchanged bounds and a conservative deviation bound of 0.01005mm. The printable base and lid are imported without simplification.
