LX0001 v2.0.0 tools

Source/LX0001.kicad_pcb is the authoritative routed four-layer board. Do not
replace it by rerunning a placement recipe. Paths below are relative to
LX0001/PCB/v2.0.0; script defaults resolve paths from the script location.

RELEASE WORKFLOW
1. generate.py without --board rebuilds the schematic, parts and connections.
   It does not route or save the PCB. sync_board_metadata.py updates native
   footprint metadata after intentional schematic/BOM changes; check its diff.
2. export_manufacturing.py runs ERC, all enabled DRC severities, schematic/PCB
   parity, verify_design.py and verify_stackup.py. It exports Gerbers, drills,
   BOM, CPL, schematic PDF and assembly drawings only after those checks pass.
3. review_current_paths.py --include-usb extracts and solves the full-stack
   wired and USB copper models. Run the separate TVS model below as well.
   KiCad Python extracts copper; NumPy/SciPy Python solves the resistor mesh.
   current_stack_solve.py uses saved layer thickness and via barrel lengths.
   validate_stack_solver.py checks analytical resistor cases/disconnection.
4. export_mechanical.py exports populated STEP/GLB/STL and checks model
   coverage, scale and handedness. It refreshes the v2 enclosure reference
   assets. render_board.py produces five views, including true orthographic
   isometric views. The underside is a 180-degree rotation about the long axis.
   Run both tools with the CadQuery environment.
5. Review the schematic PDF, placement drawings and renders. Refresh the
   order settings and cost evidence. package_release.py packages checked
   exports only; source/export hashes must match the current PCB.

A board save invalidates the earlier evidence. Rerun dependent checks and
exports after routing, placement, footprint, silkscreen or appearance changes.
The software checks establish CAD consistency, not assembled performance.
Use first-article-validation.txt for electrical, thermal, USB and RF testing.

TVS RETURN ESTIMATE
Run these as single-line commands, first with KiCad Python, then with
NumPy/SciPy Python:

python Source/tools/current_path_mesh.py Source/LX0001.kicad_pcb --full-stack --nets GND --ground-source-ref D3 --ground-sink-ref J2 --output /tmp/tvs-mesh.json
python Source/tools/current_stack_solve.py /tmp/tvs-mesh.json --current-a 1 --report /tmp/tvs.txt --json-output /tmp/tvs.json

Copper estimates exclude connector/contact resistance and do not establish
temperature ratings or transient performance. current_path_solve.py is the
older outer-layer-only solver; it cannot assess all current board return paths.
Saved report paths describe the environment where the report was generated;
source hashes identify the checked revision.

DEVELOPMENT RECIPES
route_remaining.py defaults to 0.50/0.30mm pad/drill vias and rejects drills
below 0.30mm. complete_ground.py and stitch_ground.py also retain 0.30mm
drills for every fallback. New routes still require native and independent DRC.

Other placement, fanout and router scripts preserve development recipes, not
a complete v2 rebuild procedure. Several use former v1 component positions or
removed nets. In particular, generate.py --board replaces the routed board,
rf_fanout.py targets the former two-layer layout, and flash_fanouts.py targets
the removed external flash. Do not run these recipes on the v2 release PCB.
Keep a separate working copy when adapting them. Correcting their via sizes
does not validate their obsolete placement or net assumptions.

add_silkscreen.py --apply and board_appearance.py change the native board.
Rerun the release workflow after applying either tool.
