# LX0001 v2.0.1 enclosure

Two printable parts for the **green 2P input and single green 4P output** PCB. Two pins locate the PCB. Four built-in pads support the underside at the same height as the pin shoulders. Four internal latches close the case. The integral flexible button operates BOOT/GPIO18.

The [revised base](base.stl) retains the original v2 lid interface. Print the [revised lid](lid.stl) if you want the wider integrated BOOT stem.

The stem diameter increased from 1.5mm to 2.8mm. A 1.2mm fillet blends it into a Ø5.2mm root. The Ø2.4mm contact face retains the nominal 0.6mm gap above the switch at rest. The diaphragm remains 0.4mm thick. The new stem has not been tested for durability.

[![Revised base with four built-in support pads and two locating pins](case-base.png)](case-base.png)

| Closed | Exploded | Print orientation |
| --- | --- | --- |
| [![Closed](case-closed.png)](case-closed.png) | [![Exploded](case-exploded.png)](case-exploded.png) | [![Inside](case-inside.png)](case-inside.png) |

| Item | Value |
| --- | --- |
| Assembled envelope | 63.45 × 26.30 × 15.40mm |
| PCB | LX0001 v2.0.1, 60 × 20 × 1.6mm |
| Material | PLA |
| Nozzle | 0.4mm |
| Layer height | 0.1mm |
| Supports | Disabled |
| Base orientation | Floor down, supplied STL orientation |
| Lid orientation | Outer roof down, supplied STL orientation |

Use [the 3MF](LX0001-case-print-layout.3mf) for both parts already oriented on the bed, or [base.stl](base.stl) and [lid.stl](lid.stl) separately. Select your actual printer and filament and slice again. No machine-specific G-code is included.

Before fitting the PCB, hold it component side up with USB-C on the left. The two J2 wire openings must face left, and the four J3 openings must face right. The mechanical review checks all six entries in the CAD model. Verify the same orientation on the assembled board.

Seat the PCB on the two base pins with USB-C aligned to its opening. Align the lid button over the PCB button and press the sides until the latches engage. The terminal tops remain open for screwdriver access. The USB-C aperture follows the rounded shell profile with clearance. The case is not waterproof.

The [six seating surfaces](orientation-check.png) are 3.6mm above the inside floor. The lid retains 0.22mm of nominal vertical clearance. The CAD collision and handedness checks pass against the populated PCB. The base and lid are watertight single bodies. Bambu Studio reference slicing found no whole floating islands or warnings with supports disabled. Check the fit and button action on a physical print. The CAD review covers nominal seating and vertical movement, with no full tolerance or tilt sweep.

| Editable format | Files |
| --- | --- |
| STEP | [Assembly](LX0001-case-assembly.step), [base](base.step), [lid](lid.step) |
| SketchUp | [Closed assembly](LX0001-case.skp), [exploded assembly](LX0001-case-exploded.skp), [print layout](LX0001-case-print-layout.skp) |
| Orientation check | [PCB and base from above](orientation-check.png) |
| Validation | [Mechanical review](Validation/mechanical-review.json), [slicing](Validation/slice-verification.json), [3MF import](Validation/portable-3mf.json), [SketchUp reload](sketchup-verification.json) |

The SketchUp groups are editable meshes at true millimetre scale. Use the PCB mesh only as an assembly reference. Terminal models use manufacturer envelope dimensions with illustrative recesses and screw details. The USB radius is inferred from the component model. Verify actual cable fit on the test print.

The SketchUp-only PCB reference has coincident and sub-micron sliver facets removed for reliable SDK import. Its bounds are unchanged and the conservative surface-deviation bound is 0.01005mm. See the [mesh preparation audit](Validation/sketchup-reference.json) and [actual SDK surface audit](Validation/sketchup-surface.json). The printable base and lid retain their full mesh geometry.
