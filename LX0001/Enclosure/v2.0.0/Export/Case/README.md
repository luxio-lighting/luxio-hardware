# LX0001 v2.0.0 enclosure

Two printable parts for the **green 2P input and single green 4P output** PCB. The base locates the PCB through its two mounting holes; the lid captures it without screws. Four internal latches close the case. The integral flexible button operates BOOT/GPIO18.

| Closed | Exploded | Print orientation |
| --- | --- | --- |
| [![Closed](case-closed.png)](case-closed.png) | [![Exploded](case-exploded.png)](case-exploded.png) | [![Inside](case-inside.png)](case-inside.png) |

| Item | Value |
| --- | --- |
| Assembled envelope | 63.45 × 26.30 × 15.40mm |
| PCB | LX0001 v2.0.0, 60 × 20 × 1.6mm |
| Material | PLA |
| Nozzle | 0.4mm |
| Layer height | 0.1mm |
| Supports | Disabled |
| Base orientation | Floor down, supplied STL orientation |
| Lid orientation | Outer roof down, supplied STL orientation |

Use [the 3MF](LX0001-case-print-layout.3mf) for both parts already oriented on the bed, or [base.stl](base.stl) and [lid.stl](lid.stl) separately. Select your actual printer and filament and slice again. No machine-specific G-code is included.

Fit the PCB over the base pins with components facing up, USB/input at the matching end. Align the lid's button over the PCB button and press the sides until the latches engage. The terminal tops are exposed for screwdriver access; wires enter at the two ends. The USB-C aperture follows the rounded shell profile with clearance. The case is not waterproof.

The CAD collision and handedness checks pass against the populated PCB. The two meshes are watertight single bodies, and Bambu Studio reference slicing found no whole floating islands or warnings with supports disabled. Nominal seated fit and 0.22mm upward PCB float were checked. Physical fit, latch force, fatigue and button actuation still require a test print; the collision check does not cover every tolerance or PCB tilt combination.

| Editable format | Files |
| --- | --- |
| STEP | [Assembly](LX0001-case-assembly.step), [base](base.step), [lid](lid.step) |
| SketchUp | [Closed assembly](LX0001-case.skp), [exploded assembly](LX0001-case-exploded.skp), [print layout](LX0001-case-print-layout.skp) |
| Orientation check | [PCB and base from above](orientation-check.png) |
| Validation | [Mechanical review](Validation/mechanical-review.json), [slicing](Validation/slice-verification.json), [3MF import](Validation/portable-3mf.json), [SketchUp reload](sketchup-verification.json) |

The SketchUp groups are editable meshes at true millimetre scale. The included PCB reference mesh is an assembly reference, not a printable part. Terminal models use manufacturer envelope dimensions with illustrative recesses and screw details. The USB radius is inferred from the component model; verify actual cable fit on the test print.

The SketchUp-only PCB reference has coincident and sub-micron sliver facets removed for reliable SDK import. Its bounds are unchanged and the conservative surface-deviation bound is 0.01005mm; see the [mesh preparation audit](Validation/sketchup-reference.json) and [actual SDK surface audit](Validation/sketchup-surface.json). Small facets that the SDK would otherwise merge are preserved in separate reference subgroups; the changed triangle count is recorded in the audit. The full PCB reference and all printable base/lid geometry remain unchanged.
