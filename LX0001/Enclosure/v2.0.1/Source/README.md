# LX0001 v2.0.1 enclosure source

Parametric, two-part PLA enclosure for the LX0001 v2.0.1 PCB with green screw terminals. The base locates the PCB through its mounting holes. The lid captures it without screws. Four internal latches close the case. The BOOT button uses an integral flexible diaphragm. The long outer walls are flat.

The [revised base](../Export/Case/case-base.png) has four built-in pads that seat the PCB 3.6mm above the inside floor, level with both pin shoulders. Their positions in `parameters.json` avoid exposed pads, silkscreen, via drills and the antenna area. The original v2 lid also fits the revised base.

The wire openings must face out through the two end walls. With the PCB component side up and USB-C on the left, J2 opens to the left and J3 opens to the right. The terminal tops remain open for screwdriver access. The USB-C aperture retains the rounded profile and clearance from the DEALON drawing/model. The enclosure is not waterproof.

## Build status

The user approved the layout with a single green 4P output. Final exports use the current populated PCB model and record its hash in the approval and validation reports. Final export refuses a missing or stale PCB model or a missing layout approval. Version 1 remains independent.

The selected terminal height is 8.6mm above the PCB, making the nominal case 15.4mm high with the retained underside clearance. Exact placement and clearances are controlled by `Assets/enclosure-geometry.json` and `Source/parameters.json`. A geometry change requires a fresh collision and slice review.

## Rebuild

Use the CadQuery environment in `.tools/cadquery-venv`. Run the following commands from the repository root.

```sh
python LX0001/Enclosure/v2.0.1/Source/enclosure.py --skip-pcb-reference --output /tmp/lx0001-v201-case-draft
```

This produces draft solids only. It must not be sent to a printer as a verified release.

Once the current populated PCB model is supplied, inspect the complete assembly before approval.

```sh
python LX0001/Enclosure/v2.0.1/Source/enclosure.py --draft --output /tmp/lx0001-v201-case-populated-draft
python LX0001/Enclosure/v2.0.1/Source/verify_mechanical.py --case-dir /tmp/lx0001-v201-case-populated-draft
```

This mode still requires matching PCB/model hashes and dimensions. It keeps unapproved exports outside the release folder.

For final exports, first supply the current files in `Assets`.

- `LX0001-assembled.step` and `LX0001-assembled-mm.stl` contain the populated PCB.
- `assembled-export-verification.json` records PCB and model hashes, model completeness and solid validity.
- `enclosure-geometry.json` lists mechanical datums, body bounds and connector heights.
- `layout-approval.json` records the PCB hash and the scope of the layout approval.

Run the full build in this order.

```sh
python LX0001/Enclosure/v2.0.1/Source/enclosure.py
python LX0001/Enclosure/v2.0.1/Source/prepare_sketchup_reference.py
python LX0001/Enclosure/v2.0.1/Source/verify_mechanical.py
python LX0001/Enclosure/v2.0.1/Source/export_print_3mf.py
python LX0001/Enclosure/v2.0.1/Source/slice_check.py
clang++ -std=c++17 -O2 LX0001/Enclosure/v2.0.1/Source/export_sketchup.cpp -F /Users/emile/Library/Developer/SDKs/SketchUp-2027 -framework SketchUpAPI -Wl,-rpath,/Users/emile/Library/Developer/SDKs/SketchUp-2027 -o /tmp/lx0001-v201-export-sketchup
python LX0001/Enclosure/v2.0.1/Source/export_sketchup_models.py --render
python LX0001/Enclosure/v2.0.1/Source/render_orientation_check.py
python LX0001/Enclosure/v2.0.1/Source/package_case.py
```

The build writes individual files to `Export/Case` and the complete archive to [LX0001-v2.0.1-case.zip](../Export/LX0001-v2.0.1-case.zip). Prepare the SketchUp reference before the mechanical audit, which records every reference STL hash. The audit also reads the bottom mask, bottom silkscreen and plated drill files in the PCB Gerber export. The package step checks the current hashes against the mechanical, slicing, SketchUp and orientation reports.

The mechanical audit reads the PCB placement file and `Validation/terminal-orientation.json`. A 1mm diameter probe must reach 2.5mm into each of the six modeled wire openings from the corresponding end of the case. Extending the probe to 5mm must intersect the modeled terminal body. This checks orientation and access in CAD only. Confirm the wire openings on JLCPCB’s assembly preview and on the first assembled board.

## Coordinates and printing

In PCB drawing coordinates, X points right, Y points down and Z=0 at the nominal PCB top. Constructed case solids are converted once to native KiCad STEP coordinates `(X,-Y,Z)`. The PCB reference receives a Z translation only. The asymmetric mounting-hole axes are checked against the exported base and lid to prevent mirroring regressions.

Print `base.stl` floor down and `lid.stl` outer roof down. PLA, 0.4mm nozzle, 0.1mm layers, supports disabled. `slice_check.py` checks actual toolpaths with the local Bambu Studio reference profile. Choose the real printer/filament before printing. The archive excludes G-code.

The integrated BOOT stem has grown from Ø1.5mm to Ø2.8mm. A 1.2mm radius blends it into a Ø5.2mm root at the diaphragm. The contact face is Ø2.4mm. The 0.4mm diaphragm and nominal 0.6mm gap above the seated switch are unchanged. Stem durability remains untested. Check fit, latch force and button action on a physical print.

The full PCB STEP and reference STL are retained for mechanical review. The SketchUp-only PCB viewing mesh removes coincident facets and sub-micron sliver facets that the SDK cannot reliably import. `Validation/sketchup-reference.json` records unchanged bounds, omitted area and a surface-deviation bound below 0.02mm. Facets the SDK would otherwise merge are retained in separate PCB reference subgroups. The SDK-extracted surface is checked in both directions against the full reference STL in `Validation/sketchup-surface.json`, with unchanged bounds and a conservative deviation bound of 0.01005mm. The printable base and lid are imported without simplification.
