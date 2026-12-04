"""Check SDK-extracted PCB reference surfaces against the unchanged full PCB STL.
Base/lid exact topology and reload checks remain in export_sketchup_models.py.
"""
from pathlib import Path
import argparse,hashlib,json,math
import numpy as np
import trimesh
import vtk
from vtk.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--case-dir',type=Path,default=Path(__file__).resolve().parents[3]/'Enclosure/v2.0.0/Export/Case')
args=parser.parse_args();out=args.case_dir.resolve()
source=out/'pcb-reference.stl';source_hash=hashlib.sha256(source.read_bytes()).hexdigest()
original=trimesh.load(source,force='mesh',process=False)
reports=[];cached={}
for name in ['LX0001-case','LX0001-case-exploded']:
    path=out/'Validation'/(name+'-sdk-reference.stl');digest=hashlib.sha256(path.read_bytes()).hexdigest()
    if digest in cached:
        report=dict(cached[digest]);report['sdk_mesh']=str(path.relative_to(out));reports.append(report);continue
    imported=trimesh.load(path,force='mesh',process=False)
    bounds_error=float(np.max(np.abs(original.bounds-imported.bounds)));assert bounds_error<=.0001
    merged=np.concatenate([original.triangles.reshape((-1,3)),imported.triangles.reshape((-1,3))])
    quantization=.0001
    _,indices=np.unique(np.rint(merged/quantization).astype(np.int64),axis=0,return_inverse=True)
    keys=np.sort(indices.reshape((-1,3)),axis=1).astype(np.int64)
    tokens=np.ascontiguousarray(keys).view(np.dtype((np.void,keys.dtype.itemsize*3))).ravel()
    left=tokens[:len(original.faces)];right=tokens[len(original.faces):]
    unmatched=[~np.isin(left,right),~np.isin(right,left)]
    sides=[]
    for input_mesh,target_mesh,mask,label in [(original,imported,unmatched[0],'source_to_SDK'),(imported,original,unmatched[1],'SDK_to_source')]:
        points=vtk.vtkPoints();points.SetData(numpy_to_vtk(target_mesh.vertices.astype(np.float64),deep=True))
        cells=vtk.vtkCellArray();cells.SetData(numpy_to_vtkIdTypeArray(np.arange(len(target_mesh.faces)+1,dtype=np.int64)*3,deep=True),numpy_to_vtkIdTypeArray(target_mesh.faces.astype(np.int64).ravel(),deep=True))
        data=vtk.vtkPolyData();data.SetPoints(points);data.SetPolys(cells)
        locator=vtk.vtkStaticCellLocator();locator.SetDataSet(data);locator.BuildLocator()
        maximum=0.;sample_count=0;distance2=vtk.mutable(0.);cell=vtk.mutable(0);sub=vtk.mutable(0);closest=[0.,0.,0.]
        for triangle in input_mesh.triangles[mask]:
            longest=max(np.linalg.norm(triangle[1]-triangle[0]),np.linalg.norm(triangle[2]-triangle[1]),np.linalg.norm(triangle[0]-triangle[2]))
            n=max(1,math.ceil(float(longest)/.01))
            for i in range(n+1):
                for j in range(n+1-i):
                    point=triangle[0]+(triangle[1]-triangle[0])*(i/n)+(triangle[2]-triangle[0])*(j/n)
                    locator.FindClosestPoint(point,closest,cell,sub,distance2)
                    maximum=max(maximum,math.sqrt(float(distance2)));sample_count+=1
        # Matched triangle vertices lie within sqrt(3)*quantization. For the
        # rest, distance-to-surface is1-Lipschitz and grid coverage is<=0.01mm.
        bound=max(math.sqrt(3)*quantization,maximum+.01)
        assert bound<=.02,(name,label,maximum,bound)
        sides.append({'direction':label,'facets_matched_within_quantization':int((~mask).sum()),'facets_resampled':int(mask.sum()),'surface_samples':sample_count,'maximum_sampled_distance_mm':maximum,'conservative_surface_deviation_bound_mm':bound})
    report={'sdk_mesh':str(path.relative_to(out)),'sdk_mesh_sha256':digest,'sdk_triangles':len(imported.faces),'source_triangles':len(original.faces),'bounds_error_mm':bounds_error,'source_bounds_mm':original.bounds.tolist(),'sdk_bounds_mm':imported.bounds.tolist(),'bidirectional_surface_comparison':sides,'pass':True}
    cached[digest]=report;reports.append(report)
assert hashlib.sha256(source.read_bytes()).hexdigest()==source_hash
result={'source_file':source.name,'source_sha256':source_hash,'maximum_allowed_deviation_mm':.02,'matched_vertex_quantization_mm':.0001,'unmatched_facet_grid_spacing_mm':.01,'method':'Bidirectional exact-cell closest-surface queries for unmatched triangles; matched triangle vertices bounded by quantization. Maximum unsampled distance bounded with1-Lipschitz distance-to-surface.','models':reports,'source_script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'pass':True}
(out/'Validation/sketchup-surface.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
