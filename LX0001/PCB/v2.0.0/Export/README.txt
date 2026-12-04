LX0001 v2.0.0 JLCPCB manufacturing files

Upload LX0001-v2.0.0-Gerbers.zip, JLCPCB-BOM.csv and JLCPCB-CPL.csv together.
Use JLCPCB-order-settings.txt. Board: 60 x 20mm, 4 layers, 1.6mm,
black solder mask, white silkscreen, ENIG; 35um outer / 15.2um inner copper.
Minimum routing-via drill: 0.30mm.

Both sides contain SMD parts. J2 is a green 2P through-hole input terminal
(C395878); J3 is a green 4P through-hole output terminal (C395880).
Include THT insertion/soldering; both terminals are in the BOM and CPL.
J1 uses four hybrid plated shell stakes with top-side paste.

77 fitted components; 45 component codes. L104 is DNP antenna tuning.
ESP32-S3FH4R2 contains 4MB flash and 2MB PSRAM; no external flash.
Pin assignments and power behavior are in firmware-interface.txt.

Review the supplier placement preview, pin 1 orientations and substitutions.
Terminal STEP models are mechanical approximations; supplier drawings govern fit.
This revision has passed saved-CAD checks but has not been built or qualified.
See first-article-validation.txt before a production run.

The copper model estimates conductor resistance, not temperature or surge rating.
No order has been placed by these export tools.
