"""Audit the v2.0.1 enclosure against the current populated PCB, without reflecting it."""
from pathlib import Path
import argparse, datetime, hashlib, json, re
import cadquery as cq
import numpy as np
import trimesh
from scipy.spatial import cKDTree, ConvexHull

root = Path(__file__).resolve().parents[3]
version = Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--case-dir', type=Path, default=version/'Export/Case')
args=parser.parse_args()
out=args.case_dir.resolve()
p = json.loads((version/'Source/parameters.json').read_text())
xy = json.loads((version/'Assets/enclosure-geometry.json').read_text())
build = json.loads((out/'verification.json').read_text())
assert build['pcb_reference_available'] and not build['final_pcb_overlay_required']
provenance = json.loads((version/'Assets/assembled-export-verification.json').read_text())
board_file = root/'PCB/v2.0.1/Source/LX0001.kicad_pcb'
assert provenance['pcb_sha256'] == build['pcb_sha256'] == hashlib.sha256(board_file.read_bytes()).hexdigest()
mechanical_file = root/'PCB/v2.0.1/Source/mechanical.json'
mechanical = json.loads(mechanical_file.read_text())
assert mechanical['revision'] == version.name.removeprefix('v')
assert xy['mechanical_source_sha256'] == hashlib.sha256(mechanical_file.read_bytes()).hexdigest()
assert xy['pcb_size_mm'] == mechanical['size_mm']
assert xy['output_terminal_refs'] == list(mechanical['output_connectors']) == ['J3']
for ref, connector in [('J2', mechanical['input_connectors']['J2']), ('J3', mechanical['output_connectors']['J3'])]:
    bounds = connector['body_bounds_cad_mm']
    key = connector['side_key_bounds_y_mm']
    assert xy['nominal_key_body_bounds_xy'][ref] == [bounds['x'][0], min(bounds['y'][0], key[0]), bounds['x'][1], max(bounds['y'][1], key[1])]
    assert xy['terminal']['proposed_footprint_positions'][ref] == [*connector['center_mm'], connector['rotation_deg']]
    assert xy['heights_from_mounting_face_mm'][ref] == connector['body_mm'][2]
gerbers = root/'PCB/v2.0.1/Export/Gerbers'
mask_file = gerbers/'LX0001-B_Mask.gbs'
silk_file = gerbers/'LX0001-B_Silkscreen.gbo'
drill_file = gerbers/'LX0001-PTH.drl'
terminal_report = gerbers.parent/'Validation/terminal-orientation.json'
cpl = gerbers.parent/'JLCPCB-CPL.csv'
terminals = json.loads(terminal_report.read_text())
assert terminals['pass'] and terminals['board_sha256'] == build['pcb_sha256']
assert terminals['cpl_sha256'] == hashlib.sha256(cpl.read_bytes()).hexdigest()
files = [Path(__file__).resolve(), board_file, version/'Source/enclosure.py', version/'Source/parameters.json',
         mask_file, silk_file, drill_file, terminal_report, cpl,
         mechanical_file,
         version/'Assets/enclosure-geometry.json', version/'Assets/LX0001-assembled.step',
         version/'Assets/LX0001-assembled-mm.stl', version/'Assets/assembled-export-verification.json',
         out/'base.step', out/'lid.step', *sorted(out.glob('*.stl'))]
if build['layout_approved']:
    files.append(version/'Assets/layout-approval.json')
else:
    assert out != (version/'Export/Case').resolve(), 'Unapproved audit must remain outside the release folder'
hashes = {str(f.relative_to(root)) if f.is_relative_to(root) else str(f): hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
x0,x1 = p['outer_x_mm']; y0,y1 = p['outer_y_mm']; z0 = p['floor_outer_z_mm']; top = p['roof_outer_z_mm']
base = cq.importers.importStep(str(out/'base.step')).val().translate((x0,-y1,z0))
lid = cq.importers.importStep(str(out/'lid.step')).val().translate((x0,y0,-top)).rotate((0,0,0),(1,0,0),180)
pcb = cq.importers.importStep(str(version/'Assets/LX0001-assembled.step')).val().translate((0,0,-p['pcb_model_top_z_mm']))
length,width,thickness = xy['pcb_size_mm']
board_solids = [s for s in pcb.Solids() if abs(s.BoundingBox().xlen-length)<1e-5 and abs(s.BoundingBox().ylen-width)<1e-5 and s.BoundingBox().zlen<2]
assert len(board_solids)==1
board = board_solids[0]; bounds=board.BoundingBox()
assert abs(bounds.ymin+width)<1e-5 and abs(bounds.ymax)<1e-5
# Hole axes are taken from the physical PCB rather than the case metadata.
markers={}
for name,shape,radius in [('pcb_holes',board,1.1),('base_pins',base,p['locating_pin_diameter_mm']/2),('lid_sockets',lid,p['lid_pin_socket_diameter_mm']/2)]:
    centers=set()
    for face in shape.Faces():
        if face.geomType()!='CYLINDER': continue
        cylinder=face._geomAdaptor().Cylinder(); axis=cylinder.Axis()
        if abs(cylinder.Radius()-radius)<1e-6 and abs(abs(axis.Direction().Z())-1)<1e-6:
            origin=axis.Location(); centers.add((round(origin.X(),6),round(origin.Y(),6)))
    markers[name]=sorted(centers)
    assert len(centers)==len(xy['mounting_holes']), (name,centers)
assert markers['pcb_holes']==markers['base_pins']==markers['lid_sockets'], markers
assert markers['pcb_holes']==sorted((h['xy'][0],-h['xy'][1]) for h in xy['mounting_holes'])

# Measure the actual horizontal seats in the exported STEP. The pins locate
# the board, but its weight and the BOOT load must lie within the support area.
seats_xy = {}
for face in base.Faces():
    b = face.BoundingBox()
    if b.zlen < 1e-6 and abs(b.zmin + thickness) < 1e-6 and face.normalAt().z > .999:
        seats_xy[round(face.Center().x, 5), round(-face.Center().y, 5)] = face.Area()
pads = np.array(p['support_pad_centers_mm'])
radius = p['support_pad_diameter_mm']/2
pin_xy = np.array([h['xy'] for h in xy['mounting_holes']])
assert set(seats_xy) == set(map(tuple, np.vstack((pads, pin_xy))))
assert all(abs(seats_xy[tuple(pt)] - np.pi*radius**2) < 1e-5 for pt in pads)
axis = pin_xy[1] - pin_xy[0]
offsets = (pads-pin_xy[0]) @ np.array([-axis[1],axis[0]]) / np.linalg.norm(axis)
assert offsets.min() < -radius and offsets.max() > radius
hull = ConvexHull(list(seats_xy))
button_margin = -max(hull.equations[:,:2] @ p['button_xy_mm'] + hull.equations[:,2])
assert button_margin > 0

# These KiCad mask files contain flashes only. Bound the rectangular and
# obround openings conservatively by their circumscribed circles. Gerber Y
# starts at the lower edge, whereas the enclosure drawing starts at the top.
mask = mask_file.read_text()
assert '%FSLAX46Y46*%' in mask and '%MOMM*%' in mask and 'D01*' not in mask
apertures = {}
for number, shape, w, h in re.findall(r'%ADD(\d+)([RCO]),([\d.]+)(?:X([\d.]+))?\*%', mask):
    apertures[number] = float(w)/2 if shape == 'C' else np.hypot(float(w),float(h))/2
openings = []
for line in mask.splitlines():
    if line.startswith('D'):
        aperture = apertures[line[1:-1]]
    if line.startswith('X'):
        x,y = re.fullmatch(r'X(\d+)Y(\d+)D03\*', line).groups()
        openings.append((float(x)/1e6, width-float(y)/1e6, aperture))
assert len(openings) == mask.count('D03*') > 0
silk = silk_file.read_text()
assert '%ADD10C,0.150000*%' in silk and silk.count('%ADD') == 1
segments = np.array(re.findall(r'X(\d+)Y(\d+)D02\*\s*X(\d+)Y(\d+)D01\*',silk),float)/1e6
assert len(segments) == silk.count('D01*') > 0
segments[:,1::2] = width-segments[:,1::2]
start = segments[:,:2]
vector = segments[:,2:]-start
drills = drill_file.read_text()
assert 'T1C0.300' in drills
vias = np.array(re.findall(r'X([\d.]+)Y([\d.]+)',drills.split('\nT1\n')[1].split('\nT')[0]),float)
vias[:,1] = width-vias[:,1]
ant = np.array(mechanical['antenna_clearance'])
clearances = []
for pt in pads:
    t = np.clip(np.sum((pt-start)*vector, axis=1)/np.sum(vector**2,axis=1),0,1)
    margins = {
        'edge': min(*pt, length-pt[0], width-pt[1])-radius,
        'mask_opening': min(np.linalg.norm(pt-[x,y])-r for x,y,r in openings)-radius,
        'silkscreen': min(np.linalg.norm(pt-start-vector*t[:,None],axis=1))-.075-radius,
        'via_drill': min(np.linalg.norm(pt-vias,axis=1))-.15-radius,
        'antenna': np.linalg.norm(pt-np.clip(pt,ant.min(0),ant.max(0)))-radius,
    }
    assert min(margins.values()) > .5 and margins['mask_opening'] > 1, (pt,margins)
    clearances.append({'xy_mm':pt.tolist(),'clearance_mm':{k:round(v,4) for k,v in margins.items()}})
support_review = {'coplanar_seats':len(seats_xy), 'seat_top_print_z_mm':round(-thickness-z0,4),
                  'height_above_floor_mm':round(-thickness-p['floor_inner_z_mm'],4),
                  'button_inside_support_polygon_by_mm':round(button_margin,4),
                  'pad_offsets_from_pin_axis_mm':offsets.round(4).tolist(), 'pads':clearances}
original=trimesh.load(version/'Assets/LX0001-assembled-mm.stl',force='mesh',process=False)
reference=trimesh.load(out/'pcb-reference.stl',force='mesh',process=False)
transform=np.eye(4); transform[2,3]=-p['pcb_model_top_z_mm']-z0
assert np.linalg.det(transform[:3,:3])==1
expected=trimesh.transform_points(original.vertices,transform)
assert expected.shape==reference.vertices.shape
reference_error=float(np.max(np.abs(expected-reference.vertices)))
assert reference_error<1e-5
transforms={}; mesh_results={}
for name in ['base','lid']:
    assembly_mesh=trimesh.load(out/(name+'-assembly.stl'),force='mesh',process=False)
    printed=trimesh.load(out/(name+'.stl'),force='mesh',process=False)
    print_transform=np.eye(4)
    if name=='base': print_transform[:3,3]=[-x0,y1,0]
    else:
        print_transform[:3,:3]=np.diag([1,-1,-1]); print_transform[:3,3]=[-x0,-y0,top-z0]
    assert np.linalg.det(print_transform[:3,:3])==1
    expected=trimesh.transform_points(assembly_mesh.vertices,print_transform)
    error=float(max(cKDTree(printed.vertices).query(expected)[0].max(),cKDTree(expected).query(printed.vertices)[0].max()))
    assert error<1e-5,(name,error)
    transforms[name]={'matrix':print_transform.tolist(),'determinant':1.0,'maximum_vertex_error_mm':error}
    mesh=trimesh.load(out/(name+'.stl'),force='mesh')
    assert mesh.is_watertight and mesh.is_winding_consistent and mesh.volume>0 and mesh.body_count==1
    mesh_results[name]={'watertight':True,'winding_consistent':True,'positive_volume':True,'connected_bodies':1,'volume_mm3':float(mesh.volume),'bounds_mm':mesh.bounds.tolist()}
assert len(base.Solids())==len(lid.Solids())==1 and base.isValid() and lid.isValid()
overlap=sum(s.Volume() for s in base.intersect(lid).Solids()); assert overlap<1e-7
components=[s for s in pcb.Solids() if not (abs(s.BoundingBox().xlen-length)<1e-5 and abs(s.BoundingBox().ylen-width)<1e-5 and s.BoundingBox().zlen<2)]
collisions=[]; seats=[]
for case_name,case in [('base',base),('lid',lid)]:
    common=case.intersect(board); volume=sum(s.Volume() for s in common.Solids())
    if volume>1e-7:
        b=common.BoundingBox()
        assert case_name=='base' and b.zlen<=0.00121, (case_name,volume,b.zlen)
        seats.append({'case':case_name,'volume_mm3':volume,'depth_mm':b.zlen})
    for lift in [0,p['pcb_capture_top_z_mm']]:
        for i,solid in enumerate(components):
            common=case.intersect(solid.translate((0,0,lift)))
            volume=sum(s.Volume() for s in common.Solids())
            if volume>1e-7: collisions.append({'case':case_name,'solid':i,'lift_mm':lift,'volume_mm3':volume})
assert not collisions,collisions
# Check a full press relative to the PCB. Only the circular actuator may enter
# this envelope. Maximum board lift reduces the free travel before contact.
bx, by = p['button_xy_mm']
tip = p['button_tip_z_mm']
switch_z = xy['heights_from_mounting_face_mm']['SW1']
gap = tip - switch_z
assert gap > p['pcb_capture_top_z_mm']
travel = .30
offset = .40
shaft_r = p['button_plunger_diameter_mm']/2
root_r = shaft_r + p['button_root_radius_mm']
membrane_z = top - p['button_membrane_thickness_mm']
blend_z = membrane_z - p['button_root_radius_mm']
contact = [f for f in lid.Faces() if abs(f.Center().z-tip)<1e-6 and f.BoundingBox().zlen<1e-6
           and abs(f.Center().x-bx)<1e-6 and abs(f.Center().y+by)<1e-6]
assert len(contact)==1 and abs(contact[0].Area()-np.pi*(p['button_contact_diameter_mm']/2)**2)<1e-5
press = gap + travel
shaft_sweep = cq.Solid.makeCylinder(shaft_r+offset, blend_z-tip+press, (bx,-by,tip-press))
root_sweep = cq.Solid.makeCylinder(root_r+offset, membrane_z-blend_z+press, (bx,-by,blend_z-press))
switch_caps = []
fixed_clearances = []
for solid in components:
    b = solid.BoundingBox()
    if b.xmax < bx-5 or b.xmin > bx+5 or b.ymax < -by-5 or b.ymin > -by+5:
        continue
    if abs(b.zmax-switch_z)<.001 and abs(b.center.x-bx)<.001 and abs(b.center.y+by)<.001:
        switch_caps.append(solid)
        continue
    fixed_clearances.append(min(shaft_sweep.distance(solid), root_sweep.distance(solid)))
assert len(switch_caps)==1 and shaft_sweep.distance(switch_caps[0])<1e-6
assert min(fixed_clearances)>1e-4
button_review = {'center_drawing_xy_mm':p['button_xy_mm'],'membrane_diameter_mm':p['button_membrane_diameter_mm'],
                 'membrane_thickness_mm':p['button_membrane_thickness_mm'],'plunger_tip_z_mm':tip,
                 'shaft_diameter_mm':shaft_r*2,'root_diameter_mm':root_r*2,'contact_diameter_mm':p['button_contact_diameter_mm'],
                 'rest_gap_mm':round(gap,4),'gap_with_pcb_raised_mm':round(gap-p['pcb_capture_top_z_mm'],4),
                 'switch_stroke_checked_mm':travel,'radial_offset_checked_mm':offset,
                 'swept_clearance_to_fixed_parts_mm':round(min(fixed_clearances),4),'physical_force_and_travel_tested':False}
ports=[]
for name in ['J1','J2',*xy['output_terminal_refs']]:
    b=xy['nominal_key_body_bounds_xy'][name]
    point=(-.75 if name in ['J1','J2'] else length+.75,-(b[1]+b[3])/2,1.0)
    sphere=cq.Solid.makeSphere(.05,cq.Vector(*point))
    volumes=[sum(s.Volume() for s in case.intersect(sphere).Solids()) for case in [base,lid]]
    assert max(volumes)<1e-9,(name,point,volumes)
    ports.append({'ref':name,'opening_probe_native_xyz_mm':point,'case_overlap_mm3':sum(volumes)})
# Direct a 1mm probe into each STEP recess from outside the enclosure.
# Contact Y is measured from the lower edge in the manufacturing files.
entries=[]
for ref, edge, sign, count in [('J2',0,1,2),('J3',length,-1,4)]:
    terminal = terminals[ref]
    connector = mechanical['input_connectors' if ref=='J2' else 'output_connectors'][ref]
    assert terminal['mouth_x_mm'] == connector['wire_entry_x_mm'] == edge
    assert terminal['lcsc'] == xy['terminal']['jlcpcb'][ref]
    assert len(terminal['contacts']) == count
    for contact in terminal['contacts']:
        start = (edge-3*sign, contact['xy_mm'][1]-width, 2.9)
        probe = cq.Solid.makeCylinder(.5,5.5,start,(sign,0,0))
        overlap_mm3 = sum(s.Volume() for part in [base,lid,pcb] for s in part.intersect(probe).Solids())
        assert overlap_mm3<1e-7,(ref,contact,overlap_mm3)
        # A deeper probe must hit the body behind the recess. A missing
        # connector or a probe passing beside it must fail the audit.
        deep_probe = cq.Solid.makeCylinder(.5,8,start,(sign,0,0))
        backstop = sum(s.Volume() for s in pcb.intersect(deep_probe).Solids())
        assert backstop>1e-7,(ref,contact,'terminal body missing behind wire entry')
        entries.append({'ref':ref,'net':contact['net'],'mouth_x_mm':edge,'probe_start_native_xyz_mm':start,
                        'insertion_depth_mm':2.5,'diameter_mm':1.0,'overlap_mm3':overlap_mm3,
                        'body_detected_with_5mm_probe':True})
# Full top access is checked through the roof, with no lip or blind screw wells.
access=[]
for name in ['J2',*xy['output_terminal_refs']]:
    b=xy['nominal_key_body_bounds_xy'][name]
    probe=cq.Workplane('XY').box(b[2]-b[0],b[3]-b[1],top-p['roof_inner_z_mm']+.2,centered=(False,False,False)).translate((b[0],-b[3],p['roof_inner_z_mm']-.1)).val()
    volume=sum(s.Volume() for s in lid.intersect(probe).Solids())
    assert volume<1e-7,(name,volume)
    access.append({'ref':name,'roof_overlap_mm3':volume})
long_faces=[]
for face in lid.Faces():
    b=face.BoundingBox()
    if face.geomType()=='PLANE' and b.ylen<1e-6 and (abs(b.ymin+y0)<1e-6 or abs(b.ymin+y1)<1e-6):
        long_faces.append({'y_mm':b.ymin,'x_span_mm':[b.xmin,b.xmax],'z_span_mm':[b.zmin,b.zmax]})
assert len(long_faces)==2
assert all(abs(f['z_span_mm'][0]-p['floor_inner_z_mm'])<1e-6 and abs(f['z_span_mm'][1]-top)<1e-6 for f in long_faces)
for f in files: assert hashes[str(f.relative_to(root)) if f.is_relative_to(root) else str(f)]==hashlib.sha256(f.read_bytes()).hexdigest(),str(f)
review={'layout_approved':build['layout_approved'],'reviewed_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'source_hashes_sha256':hashes,
        'physical_handedness':{'pass':True,'native_pcb_hole_axes_xy_mm':markers['pcb_holes'],'case_pin_axes_xy_mm':markers['base_pins'],'case_socket_axes_xy_mm':markers['lid_sockets'],'pcb_reference_transform':transform.tolist(),'pcb_reference_transform_determinant':1.0,'pcb_reference_maximum_vertex_error_mm':reference_error,'assembly_to_print_transforms':transforms},
        'results':{'nominal_collision_check_pass':True,'component_case_intersection_mm3':0,'full_upward_pcb_float_check':{'lift_mm':p['pcb_capture_top_z_mm'],'pass':True,'collisions':collisions},'base_lid_intersection_mm3':overlap,'support_seat_datum_overlap':seats,'printed_mesh_checks':mesh_results},
        'underside_supports':support_review,
        'solids_checked':{'pcb_reference_total':len(pcb.Solids()),'component_solids':len(components)},
        'port_review':{'end_openings':ports,'wire_entries':entries,'top_screw_access':access,'usb_nominal_aperture_mm':[p['usb_nominal_width_mm']+2*p['usb_clearance_per_side_mm'],p['usb_nominal_height_mm']+2*p['usb_clearance_per_side_mm']],'usb_corner_radius_note':'Inferred from supplier model, not dimensioned in DEALON drawing; actual cable fit must be checked.'},
        'long_outer_faces':long_faces,'assembled_envelope_mm':[x1-x0,y1-y0,top-z0],
        'button':button_review,
        'limits':['Nominal solid collision checks and pure vertical PCB float are checked; this is not a complete tolerance or tilt sweep.','Terminal models are nominal envelope geometry; manufacturer drawings govern fit.','PLA retention force, fatigue, actual switch actuation and printed fit are untested.','Case is not sealed or waterproof.'],
        'physical_fit_tested':False,'physical_load_tested':False}
validation=out/'Validation'; validation.mkdir(parents=True,exist_ok=True)
(validation/'mechanical-review.json').write_text(json.dumps(review,indent=2)+'\n')
print(json.dumps({'report':str(validation/'mechanical-review.json'),'component_collisions':0,'base_lid_overlap_mm3':overlap,'solids_checked':len(pcb.Solids())},indent=2))
