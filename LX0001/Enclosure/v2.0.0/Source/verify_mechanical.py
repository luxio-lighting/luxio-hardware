"""Audit the v2 enclosure against the current populated PCB, without reflecting it."""
from pathlib import Path
import argparse, datetime, hashlib, json
import cadquery as cq
import numpy as np
import trimesh
from scipy.spatial import cKDTree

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
board_file = root/'PCB/v2.0.0/Source/LX0001.kicad_pcb'
assert provenance['pcb_sha256'] == build['pcb_sha256'] == hashlib.sha256(board_file.read_bytes()).hexdigest()
mechanical_file = root/'PCB/v2.0.0/Source/mechanical.json'
mechanical = json.loads(mechanical_file.read_text())
assert xy['mechanical_source_sha256'] == hashlib.sha256(mechanical_file.read_bytes()).hexdigest()
assert xy['pcb_size_mm'] == mechanical['size_mm']
assert xy['output_terminal_refs'] == list(mechanical['output_connectors']) == ['J3']
for ref, connector in [('J2', mechanical['input_connectors']['J2']), ('J3', mechanical['output_connectors']['J3'])]:
    bounds = connector['body_bounds_cad_mm']
    key = connector['side_key_bounds_y_mm']
    assert xy['nominal_key_body_bounds_xy'][ref] == [bounds['x'][0], min(bounds['y'][0], key[0]), bounds['x'][1], max(bounds['y'][1], key[1])]
    assert xy['terminal']['proposed_footprint_positions'][ref] == [*connector['center_mm'], connector['rotation_deg']]
    assert xy['heights_from_mounting_face_mm'][ref] == connector['body_mm'][2]
files = [Path(__file__).resolve(), board_file, version/'Source/enclosure.py', version/'Source/parameters.json',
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
ports=[]
for name in ['J1','J2',*xy['output_terminal_refs']]:
    b=xy['nominal_key_body_bounds_xy'][name]
    point=(-.75 if name in ['J1','J2'] else length+.75,-(b[1]+b[3])/2,1.0)
    sphere=cq.Solid.makeSphere(.05,cq.Vector(*point))
    volumes=[sum(s.Volume() for s in case.intersect(sphere).Solids()) for case in [base,lid]]
    assert max(volumes)<1e-9,(name,point,volumes)
    ports.append({'ref':name,'opening_probe_native_xyz_mm':point,'case_overlap_mm3':sum(volumes)})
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
        'solids_checked':{'pcb_reference_total':len(pcb.Solids()),'component_solids':len(components)},
        'port_review':{'end_openings':ports,'top_screw_access':access,'usb_nominal_aperture_mm':[p['usb_nominal_width_mm']+2*p['usb_clearance_per_side_mm'],p['usb_nominal_height_mm']+2*p['usb_clearance_per_side_mm']],'usb_corner_radius_note':'Inferred from supplier model, not dimensioned in DEALON drawing; actual cable fit must be checked.'},
        'long_outer_faces':long_faces,'assembled_envelope_mm':[x1-x0,y1-y0,top-z0],
        'button':{'center_drawing_xy_mm':p['button_xy_mm'],'membrane_diameter_mm':p['button_membrane_diameter_mm'],'membrane_thickness_mm':p['button_membrane_thickness_mm'],'plunger_tip_z_mm':p['button_tip_z_mm'],'rest_gap_mm':p['button_tip_z_mm']-xy['heights_from_mounting_face_mm']['SW1'],'physical_force_and_travel_tested':False},
        'limits':['Nominal solid collision checks and pure vertical PCB float are checked; this is not a complete tolerance or tilt sweep.','Terminal models are nominal envelope geometry; manufacturer drawings govern fit.','PLA retention force, fatigue, actual switch actuation and printed fit are untested.','Case is not sealed or waterproof.'],
        'physical_fit_tested':False,'physical_load_tested':False}
validation=out/'Validation'; validation.mkdir(parents=True,exist_ok=True)
(validation/'mechanical-review.json').write_text(json.dumps(review,indent=2)+'\n')
print(json.dumps({'report':str(validation/'mechanical-review.json'),'component_collisions':0,'base_lid_overlap_mm3':overlap,'solids_checked':len(pcb.Solids())},indent=2))
