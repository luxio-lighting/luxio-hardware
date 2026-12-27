# LX0001

An ESP32-S3FH4R2 controller for addressable LED strips, with two 5V logic
outputs, Wi-Fi, native USB and automatic wired-input priority.

**v2.0.1** · [JLCPCB package](PCB/v2.0.1/Export/LX0001-v2.0.1-JLCPCB.zip) · [Enclosure package](Enclosure/v2.0.1/Export/LX0001-v2.0.1-case.zip)

This revision corrects the JLCPCB placement of both screw terminals.
The enclosure adds four PCB supports and a thicker BOOT button stem.

**Do not reorder v2.0.0.** Both screw terminals faced inward on the first batch.
Use a fresh upload and [check both terminal blocks](#manufacturing-and-status) before approving assembly.

## PCB

All **77 fitted components assemble on top** of the same **60 × 20mm,
four-layer board**. The connectors, button and mounting holes retain their
positions.

| | | |
| --- | --- | --- |
| [![Isometric top](PCB/v2.0.1/Export/preview-isometric-top.png)](PCB/v2.0.1/Export/preview-isometric-top.png) | [![Isometric underside](PCB/v2.0.1/Export/preview-isometric-bottom.png)](PCB/v2.0.1/Export/preview-isometric-bottom.png) | [![Input end](PCB/v2.0.1/Export/preview-centered-input-end.png)](PCB/v2.0.1/Export/preview-centered-input-end.png) |
| [![Top](PCB/v2.0.1/Export/preview-top.png)](PCB/v2.0.1/Export/preview-top.png) | [![Bottom](PCB/v2.0.1/Export/preview-bottom.png)](PCB/v2.0.1/Export/preview-bottom.png) | |

| Item | Specification |
| --- | --- |
| Board | 60 × 20mm, 4 layers, 1.6mm FR-4 |
| Appearance | Black solder mask, white silkscreen, ENIG |
| MCU | ESP32-S3FH4R2; 4MB Quad-SPI flash and 2MB Quad-SPI PSRAM in-package |
| Wireless | 2.4GHz Wi-Fi with ceramic antenna |
| Wired input | 5V–24V DC; 5A strip design target, pending thermal validation |
| USB | USB-C, native USB 2.0 data and 5V power; no USB PD |
| LED signals | GPIO16 and GPIO17 translated from 3.3V to 5V |
| Button | Centered BOOT / GPIO18 user button |
| Wire connectors | Green DORABO screw terminals: 2P input C395878, single 4P output C395880 |
| USB connector | DEALON USB-TYPE-C-018, JLCPCB C2927038 |
| Mounting | Two 2.2mm holes for M2 screws or enclosure retention |
| Fabrication | 0.30mm minimum via drill; all 77 fitted components assembled on top |

USB-C and the two-wire input sit side by side on top at the same end.
The four-wire output sits at the opposite end. Viewed from above with input
on the left, input order is **GND, VCC** and output order is
**GND, GPIO16, GPIO17, VCC**, from top to bottom. GPIO17 can be a second data
channel or a clock signal, depending on firmware and strip type. The underside
retains test pads, vias and through-hole lands; all component assembly is on top.

### GPIO

| GPIO | Function | Notes |
| --- | --- | --- |
| 0 | BOOT button | 10kΩ pull-up; hold during reset or power-up to enter download mode |
| 16 | LED data 1 | Always-enabled 5V level shifting |
| 17 | LED data 2 / clock | Always-enabled 5V level shifting |
| 18 | User button | Active-low; shares BOOT button through isolation diodes |
| 19 | USB D− | Native USB |
| 20 | USB D+ | Native USB |
| 26–32 | In-package memory | Reserved; no external connections |
| 43 | UART TX | Recovery test pad |
| 44 | UART RX | Recovery test pad |
| 45 | Unused | Unconnected; factory eFuses select the memory supply |
| 46 | Boot strap | 10kΩ pull-down |
| 1, 2, 4, 5, 6, 21 | Unused | Unconnected; no power or data-enable control required |

Firmware must use the FH4R2 memory configuration: 4MB flash and 2MB Quad-SPI
PSRAM. See the [firmware interface](PCB/v2.0.1/Source/firmware-interface.txt).
Hold the button during reset or power-up to enter ROM download mode; pressing
it alone does not reset a running controller.

### Power behavior

- A powered two-wire input supplies the controller and strip and takes priority
  over USB. USB remains available for data.
- USB alone automatically powers the controller and LED output at 5V.
- A 12V or 24V strip requires a matching wired supply. The board does not
  identify the strip voltage or convert the output supply to another voltage.
- USB has no onboard current limiter or power negotiation. Use a regulated
  5V adapter and cable rated for the total load. The USB design ceiling is 3A
  total, pending thermal validation; use wired input for the 5A strip target.
- Power selection and both data-buffer enables work without firmware control.
  Firmware generates the LED data on GPIO16/17; pull-downs hold data low at reset.

A computer USB port can be used for data with wired power present. USB-only
strip loading does not enforce host enumeration or suspend current budgets.

### Manufacturing and status

The corrected assembly still needs electrical and mechanical testing.
The [first-article checks](PCB/v2.0.1/Source/first-article-validation.txt) cover
memory, power, 5A thermal performance, USB and RF operation.

The [JLCPCB package](PCB/v2.0.1/Export/LX0001-v2.0.1-JLCPCB.zip) contains
the checked top-only fabrication and assembly files. Upload its Gerber ZIP,
BOM and CPL together and follow the
[order settings](PCB/v2.0.1/Export/JLCPCB-order-settings.txt), selecting
**Top Side** assembly and **Confirm Parts Placement**. Attach the
[terminal orientation drawing](PCB/v2.0.1/Export/JLCPCB-terminal-orientation.png).
With USB-C at upper left, J2 must open left beside USB-C and J3 must open
right at OUT. The JLCPCB CPL already sets **J2 to 90°** and **J3 to 270°**.
Use these rotations once. Check the final placement file and request photos
of both ends of the first board before approving the batch.

The BOM has **77 fitted components across 45 component codes**; L104 remains
DNP. The 2026-12-04 component-only estimate is **$10.92 per board at 100 boards**.
See the [cost summary](PCB/v2.0.1/Source/component-costs-summary.json) for the
exact snapshot. PCB fabrication, assembly, through-hole soldering, setup,
shipping and taxes are additional; stock and prices are not reserved.

## Casing

Two printed PLA parts with a snap closure, screwless PCB retention and an
integrated BOOT button. The case measures **63.45 × 26.30 × 15.40mm**.
The rounded USB opening follows the connector mouth. Screwdriver access is
from above, and wire entry remains at the ends. Designed for a 0.4mm nozzle
without supports. The [revised base](Enclosure/v2.0.1/Export/Case/base.stl)
has [four built-in support pads](Enclosure/v2.0.1/Export/Case/case-base.png)
level with the locating pin shoulders. You can reuse the original v2 lid.

The [revised lid](Enclosure/v2.0.1/Export/Case/lid.stl) widens the integrated
BOOT stem from Ø1.5mm to Ø2.8mm. A 1.2mm fillet blends the stem into a Ø5.2mm
root. The Ø2.4mm contact face sits 0.6mm above the switch at rest. The 0.4mm
diaphragm and nominal gap are unchanged. Stem durability remains untested.
Check the fit and button action before printing a batch.

| Closed | Exploded | Inside / print orientation |
| --- | --- | --- |
| [![Closed casing](Enclosure/v2.0.1/Export/Case/case-closed.png)](Enclosure/v2.0.1/Export/Case/case-closed.png) | [![Exploded casing](Enclosure/v2.0.1/Export/Case/case-exploded.png)](Enclosure/v2.0.1/Export/Case/case-exploded.png) | [![Casing inside](Enclosure/v2.0.1/Export/Case/case-inside.png)](Enclosure/v2.0.1/Export/Case/case-inside.png) |

[3MF](Enclosure/v2.0.1/Export/Case/LX0001-case-print-layout.3mf) ·
[SketchUp](Enclosure/v2.0.1/Export/Case/LX0001-case.skp) ·
[STEP](Enclosure/v2.0.1/Export/Case/LX0001-case-assembly.step) ·
[Complete package](Enclosure/v2.0.1/Export/LX0001-v2.0.1-case.zip) ·
[Print instructions](Enclosure/v2.0.1/Export/Case/README.md)

The v1 enclosure does not fit the taller v2 screw terminals.

The button center is **(30, 10)mm**. Mounting-hole centers are **(9.5, 8)mm**
and **(42, 3)mm**, measured from the top-left board corner. Use screw heads
or standoffs no larger than 4.4mm in diameter. Keep metal away from the antenna
and provide cable strain relief. The USB mouth projects 1.175mm beyond the
input board edge. Connector envelopes are recorded in
[mechanical.json](PCB/v2.0.1/Source/mechanical.json).

Custom terminal models are dimensional approximations. The shared USB model
from the JLCEDA/EasyEDA library also approximates the selected DEALON connector.
Use manufacturer drawings for enclosure fit; see
[model provenance](PCB/v2.0.1/Source/connector-models.json) and the
[USB drawing](PCB/v2.0.1/Assets/io/C2927038_USB-TYPE-C-018.pdf).

## Files

The archived v2.0.0 folders reproduce the first batch from commit `d0c9f9e`.
Keep the old placement file out of new orders.

| | Source | Assets | Export |
| --- | --- | --- | --- |
| PCB v2.0.1 | [KiCad project and tools](PCB/v2.0.1/Source/) | [Datasheets and models](PCB/v2.0.1/Assets/) | [Manufacturing files and renders](PCB/v2.0.1/Export/) |
| Enclosure v2.0.1 | [Parametric model and tools](Enclosure/v2.0.1/Source/) | [PCB reference models](Enclosure/v2.0.1/Assets/) | [Print files and renders](Enclosure/v2.0.1/Export/) |
| PCB v2.0.0 (archive only) | [KiCad project](PCB/v2.0.0/Source/) | [Datasheets](PCB/v2.0.0/Assets/) | [Original files — do not order](PCB/v2.0.0/Export/) |
| Enclosure v2.0.0 (archive) | [Original model](Enclosure/v2.0.0/Source/) | [PCB reference](Enclosure/v2.0.0/Assets/) | [Original print files](Enclosure/v2.0.0/Export/) |
| PCB v1.0.0 | [KiCad project and tools](PCB/v1.0.0/Source/) | [Datasheets and models](PCB/v1.0.0/Assets/) | [Manufacturing files and renders](PCB/v1.0.0/Export/) |
| Enclosure v1.0.0 | [Parametric model and tools](Enclosure/v1.0.0/Source/) | [PCB reference models](Enclosure/v1.0.0/Assets/) | [Print files and renders](Enclosure/v1.0.0/Export/) |

Open [LX0001.kicad_pro](PCB/v2.0.1/Source/LX0001.kicad_pro) with KiCad 10.
The saved native PCB is authoritative; development placement/router scripts
are not a complete rebuild recipe. See [tool notes](PCB/v2.0.1/Source/tools/README.txt).
