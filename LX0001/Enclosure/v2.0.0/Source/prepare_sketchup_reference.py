"""Remove sub-micron sliver facets from the viewing-only PCB mesh for SketchUp.
The full PCB reference, STEP and printable base/lid remain untouched.
"""
from pathlib import Path
import argparse, hashlib, json, math
import numpy as np
import trimesh
import vtk
from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--case-dir',type=Path,default=Path(__file__).resolve().parents[3]/'Enclosure/v2.0.0/Export/Case')
args=parser.parse_args();out=args.case_dir.resolve()
source=out/'pcb-reference.stl';source_hash=hashlib.sha256(source.read_bytes()).hexdigest()
mesh=trimesh.load(source,force='mesh',process=False);triangles=mesh.triangles
lengths=np.linalg.norm(np.stack([triangles[:,1]-triangles[:,0],triangles[:,2]-triangles[:,1],triangles[:,0]-triangles[:,2]],axis=1),axis=2)
area2=np.linalg.norm(np.cross(triangles[:,1]-triangles[:,0],triangles[:,2]-triangles[:,0]),axis=1)
altitude=area2/np.maximum(lengths.max(axis=1),1e-30)
sliver=altitude<.0001
# The SDK itself groups vertices within 0.000001mm. Remove coincident facets
# explicitly, with a conservative sqrt(3)*quantization displacement bound.
_,vertex_ids=np.unique(np.rint(triangles.reshape((-1,3))/1e-6).astype(np.int64),axis=0,return_inverse=True)
keys=np.sort(vertex_ids.reshape((-1,3)),axis=1)
_,first=np.unique(keys,axis=0,return_index=True)
duplicate=np.ones(len(triangles),dtype=bool);duplicate[first]=False
keep=~sliver&~duplicate
retained=triangles[keep]
preview=trimesh.Trimesh(vertices=retained.reshape((-1,3)),faces=np.arange(len(retained)*3).reshape((-1,3)),process=False)
assert np.max(np.abs(preview.bounds-mesh.bounds))<1e-5
assert np.array_equal(preview.triangles,retained)
# Retained facets are identical. Check omitted slivers on a <=0.01mm
# barycentric grid against the retained surface, using VTK's exact cell locator.
points=vtk.vtkPoints();points.SetData(numpy_to_vtk(preview.vertices.astype(np.float64),deep=True))
cells=vtk.vtkCellArray();cells.SetData(numpy_to_vtkIdTypeArray(np.arange(len(preview.faces)+1,dtype=np.int64)*3,deep=True),numpy_to_vtkIdTypeArray(preview.faces.astype(np.int64).ravel(),deep=True))
data=vtk.vtkPolyData();data.SetPoints(points);data.SetPolys(cells)
locator=vtk.vtkStaticCellLocator();locator.SetDataSet(data);locator.BuildLocator()
maximum=0.;sample_count=0;distance2=vtk.mutable(0.);cell=vtk.mutable(0);sub=vtk.mutable(0);closest=[0.,0.,0.]
for triangle,longest in zip(triangles[sliver],lengths[sliver].max(axis=1)):
    n=max(1,math.ceil(float(longest)/.01))
    for i in range(n+1):
        for j in range(n+1-i):
            point=triangle[0]+(triangle[1]-triangle[0])*(i/n)+(triangle[2]-triangle[0])*(j/n)
            locator.FindClosestPoint(point,closest,cell,sub,distance2)
            maximum=max(maximum,math.sqrt(float(distance2)));sample_count+=1
assert maximum<.02,maximum
# Distance-to-surface is 1-Lipschitz. Every omitted-facet point is within
# 0.01mm of this grid, so the sampled maximum plus grid spacing bounds it.
conservative_deviation_bound=maximum+.01+math.sqrt(3)*1e-6
assert conservative_deviation_bound<=.02
path=out/'pcb-sketchup-reference.stl';preview.export(path)
reloaded=trimesh.load(path,force='mesh',process=False)
assert np.array_equal(reloaded.triangles,retained)
assert hashlib.sha256(source.read_bytes()).hexdigest()==source_hash
report={'purpose':'Viewing-only SketchUp PCB reference; no printable geometry or native PCB STEP changes.','source_file':source.name,'source_sha256':source_hash,'preview_file':path.name,'preview_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'source_faces':len(triangles),'preview_faces':len(retained),'omitted_faces':int((~keep).sum()),'sliver_altitude_limit_mm':.0001,'sliver_faces':int(sliver.sum()),'sliver_surface_area_mm2':float((area2[sliver]/2).sum()),'coincident_faces_removed':int((duplicate&~sliver).sum()),'coincident_surface_area_mm2':float((area2[duplicate&~sliver]/2).sum()),'source_surface_area_mm2':float(mesh.area),'retained_facets_unchanged':True,'bounds_mm':preview.bounds.tolist(),'maximum_bound_difference_mm':float(np.max(np.abs(preview.bounds-mesh.bounds))),'distance_method':'Exact retained facets; omitted slivers sampled on barycentric grid <=0.01mm spacing against VTK cell locator. Coincident-facet coordinate bound sqrt(3)*0.000001mm. Distance function is1-Lipschitz.','surface_samples':sample_count,'maximum_sampled_surface_deviation_mm':maximum,'conservative_surface_deviation_bound_mm':conservative_deviation_bound,'maximum_allowed_deviation_mm':.02,'source_script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
(out/'Validation/sketchup-reference.json').write_text(json.dumps(report,indent=2)+'\n')
for name in ['assembly','exploded']:
    text=(out/(name+'.tsv')).read_text();assert text.count('pcb-reference.stl')==1
    (out/(name+'-sketchup.tsv')).write_text(text.replace('pcb-reference.stl','pcb-sketchup-reference.stl'))
print(json.dumps(report,indent=2))
