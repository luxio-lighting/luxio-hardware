LX0001 v2.0.0 JLCPCB manufacturing files

All 77 fitted components assemble on top. Native DRC, schematic parity,
independent drill/paste and RF/USB geometry checks pass on the final PCB.
This is an unbuilt first-article revision, not a qualified production design.

Upload LX0001-v2.0.0-Gerbers.zip, JLCPCB-BOM.csv and JLCPCB-CPL.csv together.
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
Top-only saved-CAD checks are complete. This revision has not been built
or qualified.
See first-article-validation.txt before a production run.

The copper model estimates conductor resistance, not temperature or surge rating.
No order has been placed by these export tools.
