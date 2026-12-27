LX0001 v2.0.1 tools

Source/LX0001.kicad_pcb is the authoritative routed four-layer board. Do not
replace it by rerunning a placement recipe. Paths below are relative to
LX0001/PCB/v2.0.1; script defaults resolve paths from the script location.

RELEASE WORKFLOW
1. Sync placement.json with the final native footprint positions, rotations
   and sides before generating. Its fourth value overrides the side recorded
   in core_parts.json, io_parts.json and power_parts.json. All 77 fitted parts
   must remain Top; bare test pads may remain Bottom.
   generate.py without --board rebuilds the schematic, parts and connections.
   It does not route or save the PCB. sync_board_metadata.py updates native
   footprint metadata after intentional schematic/BOM changes; check its diff.
2. export_manufacturing.py runs ERC, all enabled DRC severities, schematic/PCB
   parity, verify_design.py and verify_stackup.py. It exports Gerbers, drills,
   BOM, CPL, schematic PDF and assembly drawings only after those checks pass.
   The JLCPCB CPL applies a 180-degree offset for J2/C395878 and J3/C395880.
   Their native KiCad angles remain -90 and +90 degrees. Never upload
   kicad-positions.csv to JLCPCB. package_release.py independently expects
   J2 at 90 degrees and J3 at 270 degrees. verify_terminals.py projects
   the supplier pins onto the actual Gerber ZIP and checks the wire faces,
   drilled holes, net assignments and front insertion marks.
   Recheck the supplier footprint
   before changing either part. Verify both ends in JLCPCB's DFM using
   Export/JLCPCB-terminal-orientation.png.
3. Run the USB geometry check with KiCad Python:
   python Source/tools/verify_usb_layout.py --board Source/LX0001.kicad_pcb --output Export/Validation/usb-layout.json
   It verifies physical connector orientation, both plug paths, MCU continuity,
   signal-via geometry, <=1.0mm pair skew and filled In2 ground under the B.Cu
   pair centerlines and copper edges. Its report binds the board and checker
   hashes; package_release.py rejects stale or failing evidence. This does
   not establish measured impedance or USB compliance.
4. review_current_paths.py --include-usb extracts and solves the full-stack
   wired and USB copper models. Run the separate TVS model below as well.
   KiCad Python extracts copper; NumPy/SciPy Python solves the resistor mesh.
   current_stack_solve.py uses saved layer thickness and via barrel lengths.
   validate_stack_solver.py checks analytical resistor cases/disconnection.
5. export_mechanical.py exports populated STEP/GLB/STL and checks model
   coverage, scale and handedness. It refreshes the v2 enclosure reference
   assets. render_board.py produces five views, including true orthographic
   isometric views. The underside is a 180-degree rotation about the long axis.
   Run both tools with the CadQuery environment.
6. Review the schematic PDF, placement drawings and renders. Refresh the
   order settings and cost evidence. package_release.py packages checked
   exports only; source/export hashes must match the current PCB.

The 2026-12-04 component-price snapshot is retained for the top-only relayout:
part identities, quantities, values and prices did not change. The cost
summaries record the side-only metadata/hash update separately; it is not a
new stock check or assembly quote. If later changes affect sourcing or
quantity, refresh the actual cost data rather than only its hash bindings.

The earlier two-sided terminal-revision report is preserved unchanged under
Assets/review-history/two-sided-four-position-output. Its routing and DRC
claims apply only to its recorded PCB hash. Source/all-top-revision.json
tracks the new relayout and must be completed from final routed-board checks.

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
