"""LX0001 two-part screwless enclosure; build with CadQuery 2.8.
Construction uses the 2D PCB drawing's X/right and Y/down coordinates, mm.
Before export, both solids are converted to physical right-handed CAD axes:
X unchanged, Y negated, Z up. The original PCB reference is never reflected.
The PCB STEP and connector dimension files remain unchanged.
"""
from pathlib import Path
import argparse, json, hashlib
import cadquery as cq
import numpy as np
import trimesh

ROOT = Path(__file__).resolve().parents[3]
VERSION = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, default=VERSION/'Export/Case')
parser.add_argument('--draft', action='store_true', help='Build and audit outside the release folder before layout approval')
parser.add_argument('--skip-pcb-reference', action='store_true', help='Draft geometry only; never use for fabrication')
args = parser.parse_args()
OUT = args.output.resolve()
reference_file = VERSION/'Assets/LX0001-assembled-mm.stl'
reference_available = reference_file.exists() and not args.skip_pcb_reference
assert not (args.skip_pcb_reference or args.draft) or OUT != (VERSION/'Export/Case').resolve(), 'Draft geometry must use a separate output directory'
assert reference_available or args.skip_pcb_reference, 'Final exports require the current populated PCB model'
pcb_source = ROOT/'PCB/v2.0.1/Source/LX0001.kicad_pcb'
pcb_sha256 = hashlib.sha256(pcb_source.read_bytes()).hexdigest()
if reference_available:
    provenance = json.loads((VERSION/'Assets/assembled-export-verification.json').read_text())
    assert provenance['pcb_sha256'] == pcb_sha256, 'PCB reference is stale'
    for name in ['LX0001-assembled.step', 'LX0001-assembled-mm.stl']:
        assert provenance['sha256'][name] == hashlib.sha256((VERSION/'Assets'/name).read_bytes()).hexdigest(), name
    assert provenance['all_solids_valid'] and not provenance['missing_models'], 'Incomplete PCB model'
    if not args.draft:
        approval = json.loads((VERSION/'Assets/layout-approval.json').read_text())
        assert approval['approved'] and approval['pcb_sha256'] == pcb_sha256, 'PCB layout approval is needed before final enclosure exports' 
OUT.mkdir(parents=True, exist_ok=True)
p = json.loads((Path(__file__).parent/'parameters.json').read_text())
xy = json.loads((VERSION/'Assets/enclosure-geometry.json').read_text())
if reference_available:
    assert xy['pcb_sha256'] == pcb_sha256, 'Mechanical dimensions have not been verified against the current PCB'
x0, x1 = p['outer_x_mm']; y0, y1 = p['outer_y_mm']
z0 = p['floor_outer_z_mm']; floor = p['floor_inner_z_mm']
roof = p['roof_inner_z_mm']; top = p['roof_outer_z_mm']
r = p['outer_corner_radius_mm']
side_clearance=p['pcb_side_clearance_mm']; inner_t=p['inner_wall_thickness_mm']; fit=p['wall_fit_clearance_mm']
left_inner=-side_clearance; left_outer=left_inner-inner_t
right_inner=20+side_clearance; right_outer=right_inner+inner_t
cap_left=left_outer-fit; cap_right=right_outer+fit
beam_w=p['snap_beam_width_mm']; slot_w=p['snap_slot_width_mm']; root_z=p['snap_root_z_mm']; tip_z=p['snap_tip_z_mm']
projection=fit+p['snap_engagement_mm']
boss_r=p['boss_diameter_mm']/2; pin_r=p['locating_pin_diameter_mm']/2
seat_z = -xy['pcb_size_mm'][2]
capture_z=p['pcb_capture_top_z_mm']; pin_tip=p['pin_tip_z_mm']
bx,by=p['button_xy_mm']
usb_center_z=p['usb_nominal_height_mm']/2+p['usb_opening_vertical_offset_mm']
usb_clearance=p['usb_clearance_per_side_mm']
end_y0=-p['end_wall_side_margin_mm']; end_y1=20+p['end_wall_side_margin_mm']
end_cut_y0=end_y0-p['end_wall_side_fit_mm']; end_cut_y1=end_y1+p['end_wall_side_fit_mm']

# The floor's outer flange is also the lid's seating stop.
base = cq.Workplane('XY').box(x1-x0,y1-y0,floor-z0,centered=(False,False,False)).translate((x0,y0,z0)).edges('|Z').fillet(r)
outer_limit = cq.Workplane('XY').box(x1-x0,y1-y0,top-z0,centered=(False,False,False)).translate((x0,y0,z0)).edges('|Z').fillet(r)
# Nested inner side walls leave room for inward snap deflection, outside the PCB.
for ya,yb in [(left_outer,left_inner),(right_inner,right_outer)]:
    wall = cq.Workplane('XY').box(60.25,yb-ya,tip_z-floor,centered=(False,False,False)).translate((.1,ya,floor))
    base = base.union(wall)
# The base carries only the middle of each lower end face. The lid owns the
# complete outer corners, keeping both long faces continuous and flat.
# A 0.1mm gap to the inner sidewalls avoids a non-manifold edge-only junction;
# each wall has its own full-width bond to the floor.
base = base.union(cq.Workplane('XY').box(1.5,end_y1-end_y0,usb_center_z-floor,centered=(False,False,False)).translate((-1.5,end_y0,floor)))
base = base.union(cq.Workplane('XY').box(1.5,end_y1-end_y0,-.2-floor,centered=(False,False,False)).translate((60.45,end_y0,floor)))
base = base.intersect(outer_limit)

# Rounded slots form four long vertical cantilevers. Their windows are hidden
# inside the continuous lid skirt when assembled.
for xc in p['snap_centers_x_mm']:
    for ya,yb,side in [(left_outer,left_inner,-1),(right_inner,right_outer,1)]:
        for sx in [xc-(beam_w+slot_w)/2,xc+(beam_w+slot_w)/2]:
            slot = cq.Workplane('XY').box(slot_w,inner_t+1.5,tip_z+1-(root_z+slot_w/2),centered=(False,False,False)).translate((sx-slot_w/2,ya-.7,root_z+slot_w/2))
            round_end = cq.Workplane('XZ').center(sx,root_z+slot_w/2).circle(slot_w/2).extrude(3,both=True).translate((0,(ya+yb)/2,0))
            base = base.cut(slot.union(round_end))
        if side == -1:
            profile=[(left_outer,tip_z-1.6),(left_outer-projection,tip_z-1.1),(left_outer-projection,tip_z-.6),(left_outer,tip_z)]
        else:
            profile=[(right_outer,tip_z-1.6),(right_outer+projection,tip_z-1.1),(right_outer+projection,tip_z-.6),(right_outer,tip_z)]
        hook = cq.Workplane('YZ',origin=(xc-(beam_w-.8)/2,0,0)).polyline(profile).close().extrude(beam_w-.8)
        base = base.union(hook)

for hole in xy['mounting_holes']:
    x,y=hole['xy']
    boss=cq.Workplane('XY',origin=(x,y,floor)).circle(boss_r).extrude(seat_z-floor)
    pin=cq.Workplane('XY',origin=(x,y,seat_z)).circle(pin_r).extrude(pin_tip-.5-seat_z)
    tip=cq.Workplane('XY',origin=(x,y,pin_tip-.5)).circle(pin_r).workplane(offset=.5).circle(max(.4,pin_r-.35)).loft()
    base=base.union(boss).union(pin).union(tip)

# Flat pads on both sides of the H1–H2 pivot line. Only the original two
# locating pins pass through the board. All six seats share one print layer.
pads = cq.Workplane('XY', origin=(0, 0, floor)).pushPoints(
    p['support_pad_centers_mm']).circle(p['support_pad_diameter_mm']/2).extrude(seat_z-floor)
base = base.union(pads)

# Continuous outer cap. It prints exterior down, as an open cup.
lid=cq.Workplane('XY').box(x1-x0,y1-y0,top-floor,centered=(False,False,False)).translate((x0,y0,floor)).edges('|Z').fillet(r)
end_clear=p['inner_corner_end_clearance_mm']
cavity=cq.Workplane('XY').box(60.45+2*end_clear,cap_right-cap_left,roof-floor+.2,centered=(False,False,False)).translate((-end_clear,cap_left,floor-.2)).edges('|Z').fillet(.35)
lid=lid.cut(cavity)
# The roof is nominally flush with the 8.6mm terminal tops. The original
# local USB ceiling is retained as a parameter if the roof is lowered later.
usb_bounds=xy['nominal_key_body_bounds_xy']['J1']
usb_ceiling=p['usb_ceiling_z_mm']
if usb_ceiling>roof:
    usb_pocket=cq.Workplane('XY').box(usb_bounds[2]+usb_clearance,usb_bounds[3]-usb_bounds[1]+2*usb_clearance,usb_ceiling-roof+.01,centered=(False,False,False)).translate((0,usb_bounds[1]-usb_clearance,roof-.01))
    lid=lid.cut(usb_pocket)
# The parting joint stays on the end faces, with 1mm-wide corner returns.
# The connector openings still meet the open rim for support-free printing.
lid=lid.cut(cq.Workplane('XY').box(1.82,end_cut_y1-end_cut_y0,usb_center_z+p['end_seam_clearance_mm']-(floor-.1),centered=(False,False,False)).translate((-1.51,end_cut_y0,floor-.1)))
lid=lid.cut(cq.Workplane('XY').box(1.82,end_cut_y1-end_cut_y0,-.2+p['end_seam_clearance_mm']-(floor-.1),centered=(False,False,False)).translate((60.15,end_cut_y0,floor-.1)))
# Close-fitting rounded USB profile, split across the two input end faces.
# DEALON width/height are dimensioned; corner R1.0 is inferred from the shared
# library model, with 0.30mm horizontal, 0.20mm lower and 0.40mm upper clearance.
# It is not an authenticated
# exact profile of the manufactured connector.
usb=cq.Workplane('YZ',origin=(-1.7,5.25,usb_center_z)).rect(p['usb_nominal_width_mm']+2*usb_clearance,p['usb_nominal_height_mm']+2*usb_clearance).extrude(2.5).edges('|X').fillet(p['usb_inferred_corner_radius_mm']+usb_clearance)
# End ports and roof openings use the complete terminal envelope, including
# the 0.42mm interlock key. Both openings share the same side planes so there
# is no projecting tooth where the end face meets the roof window.
body_bounds=xy['nominal_key_body_bounds_xy']; clear=p['terminal_top_clearance_mm']
input_y0=body_bounds['J2'][1]-clear; input_y1=body_bounds['J2'][3]+clear
output_y0=min(body_bounds[ref][1] for ref in xy['output_terminal_refs'])-clear
output_y1=max(body_bounds[ref][3] for ref in xy['output_terminal_refs'])+clear
wirein=cq.Workplane('XY').box(2.5,input_y1-input_y0,top+.5,centered=(False,False,False)).translate((-1.7,input_y0,-.2))
wireout=cq.Workplane('XY').box(2.5,output_y1-output_y0,top+.3-(floor-.1),centered=(False,False,False)).translate((60.0,output_y0,floor-.1))
base=base.cut(usb).cut(wirein)
lid=lid.cut(usb).cut(wirein).cut(wireout)
# Open terminal tops expose all six screws without blind access wells.
for bb in [(x0-.9,input_y0,body_bounds['J2'][2]+clear,input_y1),
           (min(body_bounds[ref][0] for ref in xy['output_terminal_refs'])-clear,output_y0,x1+.9,output_y1)]:
    access=cq.Workplane('XY').box(bb[2]-bb[0],bb[3]-bb[1],top-roof+.3,centered=(False,False,False)).translate((bb[0],bb[1],roof-.1)).edges('|Z').fillet(.3)
    lid=lid.cut(access)
# Relief for the PCB edge where the shallow input wall reaches slightly past X0.
relief=cq.Workplane('XY').box(.7,20.6,2.2,centered=(False,False,False)).translate((-.3,-.3,-1.9))
base=base.cut(relief);lid=lid.cut(relief)

for xc in p['snap_centers_x_mm']:
    for side in [-1,1]:
        if side==-1: profile=[(cap_left+.05,tip_z-1.8),(cap_left-p['snap_engagement_mm']-.3,tip_z-1.2),(cap_left-p['snap_engagement_mm']-.3,tip_z-.5),(cap_left+.05,tip_z+.1)]
        else: profile=[(cap_right-.05,tip_z-1.8),(cap_right+p['snap_engagement_mm']+.3,tip_z-1.2),(cap_right+p['snap_engagement_mm']+.3,tip_z-.5),(cap_right-.05,tip_z+.1)]
        recess=cq.Workplane('YZ',origin=(xc-(beam_w-.3)/2,0,0)).polyline(profile).close().extrude(beam_w-.3)
        lid=lid.cut(recess)

for hole in xy['mounting_holes']:
    x,y=hole['xy']
    capture=cq.Workplane('XY',origin=(x,y,capture_z)).circle(boss_r).extrude(roof-capture_z+.01)
    socket=cq.Workplane('XY',origin=(x,y,capture_z-.1)).circle(p['lid_pin_socket_diameter_mm']/2).extrude(pin_tip-capture_z+.7)
    lid=lid.union(capture).cut(socket)

# Fingernail purchase points expose the base flange. The inner base wall
# remains behind each notch, so there is no direct opening to the PCB.
for yc in [y0+.5,y1-.5]:
    grip=cq.Workplane('XZ',origin=(0,yc,0)).polyline([(26,floor-.1),(26,floor+.4),(27,floor+1.2),(33,floor+1.2),(34,floor+.4),(34,floor-.1)]).close().extrude(1.2,both=True)
    lid=lid.cut(grip)

# Keep the four-layer diaphragm flexible. The root blends into the diaphragm
# and narrows toward the switch when printed with the outside face down.
membrane_z=top-p['button_membrane_thickness_mm']
pocket=cq.Workplane('XY',origin=(bx,by,roof-.01)).circle(p['button_membrane_diameter_mm']/2).extrude(membrane_z-roof+.01)
lid=lid.cut(pocket)
shaft_r=p['button_plunger_diameter_mm']/2
contact_r=p['button_contact_diameter_mm']/2
blend=p['button_root_radius_mm']
tip=p['button_tip_z_mm']
assert 0 < contact_r <= shaft_r and 0 < blend < membrane_z-tip-p['button_tip_chamfer_mm']
plunger=(cq.Workplane('XZ',origin=(bx,by,0))
         .moveTo(0,tip).lineTo(contact_r,tip)
         .lineTo(shaft_r,tip+p['button_tip_chamfer_mm']).lineTo(shaft_r,membrane_z-blend)
         .threePointArc((shaft_r+blend*(1-2**-.5),membrane_z-blend*(1-2**-.5)),
                        (shaft_r+blend,membrane_z))
         .lineTo(0,membrane_z).close().revolve(360,(0,0),(0,1)))
lid=lid.union(plunger)
# Tiny recessed center mark lies above the solid stem, not the flexible ring.
mark=cq.Workplane('XY',origin=(bx,by,top-.2)).circle(p['button_mark_diameter_mm']/2).extrude(.3)
lid=lid.cut(mark)

# KiCad's top-view drawing has Y down. Keeping that sign with Z up in a
# right-handed CAD model would mirror the real PCB. Convert the constructed
# case here; all printable and editable exports then share the PCB STEP axes.
base=base.clean().mirror('XZ');lid=lid.clean().mirror('XZ')
assert len(base.solids().vals())==1 and base.val().isValid(), 'Base must be one valid solid'
assert len(lid.solids().vals())==1 and lid.val().isValid(), 'Lid must be one valid solid'
intersection=base.intersect(lid)
collision_volume=sum(s.Volume() for s in intersection.solids().vals())
assert collision_volume < 1e-6, f'Base/lid interference: {collision_volume}mm3'

# Native coordinates for editable assembly; positive Z puts base floor on ground.
base_assm=base.translate((0,0,-z0));lid_assm=lid.translate((0,0,-z0))
base_print=base.translate((-x0,y1,-z0))
lid_print=lid.rotate((0,0,0),(1,0,0),180).translate((-x0,-y0,top))
for name,obj in [('base',base_print),('lid',lid_print),('base-assembly',base_assm),('lid-assembly',lid_assm)]:
    cq.exporters.export(obj,str(OUT/f'{name}.stl'),tolerance=.035,angularTolerance=.12)
    if name in ['base','lid']: cq.exporters.export(obj,str(OUT/f'{name}.step'))
assembly=cq.Assembly(name='LX0001 v2.0.1 screwless case')
assembly.add(base_assm,name='Base',color=cq.Color(.15,.19,.22))
assembly.add(lid_assm,name='Lid',color=cq.Color(.78,.81,.82))
assembly.export(str(OUT/'LX0001-case-assembly.step'))

# PCB mesh serves only as a fit reference, not a printable shell.
transform=np.eye(4);transform[2,3]=-p['pcb_model_top_z_mm']-z0
assert np.linalg.det(transform[:3,:3])==1, 'Physical PCB reference must not be mirrored'
if reference_available:
    pcb=trimesh.load(reference_file,force='mesh',process=False)
    pcb.apply_transform(transform)
    pcb.export(OUT/'pcb-reference.stl')

mesh_checks={}
for name in ['base','lid']:
    mesh=trimesh.load(OUT/f'{name}.stl',force='mesh')
    mesh_checks[name]={'watertight':bool(mesh.is_watertight),'winding_consistent':bool(mesh.is_winding_consistent),'volume_mm3':float(mesh.volume),'bounds_mm':mesh.bounds.tolist(),'faces':len(mesh.faces),'connected_bodies':int(mesh.body_count)}
    assert mesh.is_watertight and mesh.is_winding_consistent and mesh.volume>0 and mesh.body_count==1

report={'pcb_sha256':pcb_sha256, 'layout_approved':reference_available and not args.draft, 'pcb_reference_available':reference_available, 'final_pcb_overlay_required':not reference_available, 'parameters':p,'base_lid_overlap_mm3':collision_volume,'print_meshes':mesh_checks,'physical_fit_tested':False,'coordinates':{'construction':'2D PCB drawing coordinates: X right, Y down; converted before export','physical_assembly':f'Original KiCad STEP axes: X right, Y up in top view, Z toward top components; PCB top Z={-z0:g}mm','construction_to_physical':'(x,y,z) -> (x,-y,z)','pcb_reference_transform':transform.tolist(),'pcb_reference_transform_determinant':float(np.linalg.det(transform[:3,:3]))},'button_note':f'Continuous{p["button_membrane_diameter_mm"]}mm diameter,{p["button_membrane_thickness_mm"]}mm thick PLA membrane;{p["button_tip_z_mm"]-2}mm nominal switch gap. No assumed housing-stop geometry; force/travel requires physical fit testing.','pcb_capture_gap_mm':1.6+capture_z,'intended_print_orientation':'STL base floor down; STL lid exterior roof down; no supports.'}
(OUT/'verification.json').write_text(json.dumps(report,indent=2)+'\n')
for filename,lid_dz in [('assembly.tsv',0),('exploded.tsv',16)]:
    (OUT/filename).write_text('# name\tSTL\tRGB\ttranslation mm\nBase\tbase-assembly.stl\t48,58,66\t0,0,0\nLid\tlid-assembly.stl\t195,204,209\t0,0,'+str(lid_dz)+'\n'+('PCB reference\tpcb-reference.stl\t35,80,50\t0,0,0\n' if reference_available else ''))
(OUT/'print-layout.tsv').write_text('# Printable parts, already oriented on bed\nBase\tbase.stl\t48,58,66\t0,0,0\nLid\tlid.stl\t195,204,209\t0,35,0\n')
print(json.dumps({'overlap_mm3':collision_volume,'mesh_checks':mesh_checks},indent=2))
