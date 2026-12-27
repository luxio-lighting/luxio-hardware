LX0001 v2.0.1 JLCPCB manufacturing files

All 77 fitted components assemble on top. Native DRC, schematic parity,
independent drill/paste and RF/USB geometry checks pass on the final PCB.
The first v2.0.0 batch had both screw terminals facing inward. This package corrects
their orientation. The corrected assembly still requires first-article testing.

Use a fresh upload and enable Confirm Parts Placement. Attach
JLCPCB-terminal-orientation.png and copy the assembly remark from the order
settings. Do not reuse the previous placement file or use kicad-positions.csv.

Top view with USB-C at upper left, screw heads facing up
  J2 (2P) opens LEFT beside USB-C. The small tabs sit at the TOP of J2.
  J3 (4P) opens RIGHT at OUT. The small tabs sit at the BOTTOM of J3.
The arrows start on the WIRE side and show wire insertion. The JLCPCB CPL
already includes the correction (J2 90 degrees, J3 270 degrees). Check
both wire faces in the final DFM and request first-unit photos of both ends.

Upload LX0001-v2.0.1-Gerbers.zip, JLCPCB-BOM.csv and JLCPCB-CPL.csv together.
Use JLCPCB-order-settings.txt. Board: 60 x 20mm, 4 layers, 1.6mm,
black solder mask, white silkscreen, ENIG; 35um outer / 15.2um inner copper.
Minimum routing-via drill: 0.30mm.

Select Top Side assembly. All 77 fitted components must be mounted on top. J2 is a green 2P through-hole input terminal
(C395878); J3 is a green 4P through-hole output terminal (C395880).
Include THT insertion/soldering; both terminals are in the BOM and CPL.
J1 uses four hybrid plated shell stakes with top-side paste.
Every fitted-part CPL row must be Top. No B.Paste objects are permitted; an
empty B.Paste Gerber is harmless. Bottom copper, test pads and through-hole
lands/drills are allowed and do not require bottom component assembly.

77 fitted components; 45 component codes. L104 is DNP antenna tuning.
ESP32-S3FH4R2 contains 4MB flash and 2MB PSRAM; no external flash.
Pin assignments and power behavior are in firmware-interface.txt.

Review the supplier placement preview, pin 1 orientations and substitutions.
Terminal STEP models are mechanical approximations; supplier drawings govern fit.
See first-article-validation.txt before a production run.

The copper model estimates conductor resistance, not temperature or surge rating.
No order has been placed by these export tools.
