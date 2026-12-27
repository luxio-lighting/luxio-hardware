"""Dimension-faithful DORABO connector envelopes. Small recess/clamp details are illustrative.
Source generator for the fitted green input/output connectors; native PCB remains unchanged.
"""
from pathlib import Path
import cadquery as cq
import json,hashlib
root=Path(__file__).resolve().parents[2]
assert root.name == 'v2.0.1'
modeldir=root/'Source/libraries/models';footdir=root/'Source/libraries/LX0001.pretty';assetdir=root/'Assets/connectors'
for d in (modeldir,footdir,assetdir):d.mkdir(parents=True,exist_ok=True)
configs=[]
for n,code in [(2,'C395878'),(4,'C395880')]:
 configs.append(dict(code=code,n=n,name=f'DORABO_DB125_3p81_{n}P_GN_S',part=f'DB125-3.81-{n}P-GN-S',pitch=3.81,width=n*3.81,rear=3.90,front=3.50,height=8.60,key=.42,keyside=-1,pinx=.85,piny=.50,lead=3.50 if n==2 else 3.40,hole=1.20,pad=2.20,color=(.04,.28,.10),rating='10A/300V UL',drawing='DB125-3.81-XXP-C-S T0-1 '+('2022-11-26' if n==2 else '2022-04-06'),datasheet=f'https://www.lcsc.com/datasheet/lcsc_datasheet_2304061030_DORABO-DB125-3-81-{n}P-GN-S_{code}.pdf'))
for c in configs:
    w,r,f,h=c['width'],c['rear'],c['front'],c['height']
    pins=[(i-(c['n']-1)/2)*c['pitch'] for i in range(c['n'])]
    profile=[(-f,0),(r,0),(r,5.75),(3.23,5.75),(2.18,h),(-1.92,h),(-3.05,5.75),(-f,5.75)]
    body=cq.Workplane('YZ',origin=(-w/2,0,0)).polyline(profile).close().extrude(w)
    for y in (-f+.35,r-.35):
        body=body.union(cq.Workplane('XY').box(c['key'],.5,h*.60).translate((c['keyside']*(w/2+c['key']/2),y,h*.30)))
        body=body.cut(cq.Workplane('XY').box(c['key']+.06,.58,h*.61).translate((-c['keyside']*(w/2-.17),y,h*.305)))
    asm=cq.Assembly(name=c['name']+'_mechanical_approximation');parts=[]
    for i,x in enumerate(pins,1):
        wx,wy,wh,wz,well,screwz=2.55,3.4,4.1,3.2,1.48,6.65
        body=body.cut(cq.Workplane('XY').box(wx,wy,wh).translate((x,-f+wy/2-.15,wz)))
        body=body.cut(cq.Workplane('XY',origin=(x,0,h-3.35)).circle(well).extrude(3.6))
        pin=cq.Workplane('XY').box(c['pinx'],c['piny'],c['lead']).translate((x,0,-c['lead']/2))
        clamp=cq.Workplane('XY').box(wx-.2,wy-.6,wh-1.4).translate((x,-1.0,wz-.2))
        clamp=clamp.cut(cq.Workplane('XY').box(wx-1.0,wy,wh-2.6).translate((x,-1.0,wz-.3)))
        screw=cq.Workplane('XY',origin=(x,0,screwz)).circle(well-.16).extrude(.7)
        screw=screw.cut(cq.Workplane('XY').box(2*well+.04,.48,.42).translate((x,0,screwz+.6)).rotate((x,0,0),(x,0,1),30))
        for item,label in ((pin,'pin'),(clamp,'clamp'),(screw,'screw')):
            asm.add(item,name=f'{label}_{i}',color=cq.Color(.73,.73,.75));parts.append(item.val())
    asm.add(body,name='PA66_body',color=cq.Color(*c['color']));parts.append(body.val())
    steppath=modeldir/(c['name']+'_mechanical.step');asm.export(str(steppath))
    xmin=-w/2-(c['key'] if c['keyside']==-1 else 0)
    xmax=w/2+(c['key'] if c['keyside']==1 else 0)
    txt=f'''(footprint "{c['name']}"
  (version 20241229) (generator "pcbnew") (layer "F.Cu")
  (descr "{c['part']} {c['code']}; {c['rating']}; drawing {c['drawing']}; wire entry +Y; origin pin-row centre; custom mechanical STEP")
  (tags "DORABO {c['code']} screw terminal THT") (attr through_hole)
  (property "Reference" "J?" (at 0 {-r-.9}) (layer "F.Fab") (effects (font (size 1 1) (thickness .15))))
  (property "Value" "{c['part']}" (at 0 {f+1.1}) (layer "F.Fab") (effects (font (size .8 .8) (thickness .12))))
  (property "Datasheet" "{c['datasheet']}" (at 0 0) (layer "F.Fab") hide (effects (font (size 1 1) (thickness .15))))
  (property "LCSC" "{c['code']}" (at 0 0) (layer "F.Fab") hide (effects (font (size 1 1) (thickness .15))))
  (fp_rect (start {-w/2} {-r}) (end {w/2} {f}) (stroke (width .10) (type solid)) (fill none) (layer "F.Fab"))
  (fp_rect (start {xmin-.25} {-r-.25}) (end {xmax+.25} {f+.25}) (stroke (width .05) (type solid)) (fill none) (layer "F.CrtYd"))
  (fp_rect (start {-w/2+.25} {-r-.13}) (end {w/2-.25} 3.10) (stroke (width .15) (type solid)) (fill none) (layer "F.SilkS"))
  (fp_text user "WIRE" (at 0 2.10) (layer "F.SilkS") (effects (font (size .90 .90) (thickness .16))))
  (fp_text user "${{REFERENCE}}" (at 0 -2.40) (layer "F.SilkS") (effects (font (size 1 1) (thickness .16))))
'''
    # Show both male interlocks. Insertion arrows start on the wire face.
    for y in (-3.75,2.50):
        txt+=f'  (fp_rect (start {xmin:.3f} {y}) (end {-w/2+.25:.3f} {y+.5}) (stroke (width .15) (type solid)) (fill solid) (layer "F.SilkS"))\n'
    for x in (-w/2+1.38,w/2-1.38):
        for dx,y in ((0,2.76),(-.42,1.98),(.42,1.98)):
            txt+=f'  (fp_line (start {x:.3f} 1.52) (end {x+dx:.3f} {y}) (stroke (width .18) (type solid)) (layer "F.SilkS"))\n'
    for y in (-r+.1,f-.6):
        a,b=(xmin,-w/2) if c['keyside']==-1 else (w/2,xmax)
        txt+=f'  (fp_rect (start {a} {y}) (end {b} {y+.5}) (stroke (width .10) (type solid)) (fill none) (layer "F.Fab"))\n'
    for i,x in enumerate(pins,1):
        # Independent poles. The supplier numbers the row from the other
        # end, so a square land would give the wrong orientation cue.
        txt+=f'  (pad "{i}" thru_hole circle (at {x:.3f} 0) (size {c["pad"]} {c["pad"]}) (drill {c["hole"]}) (layers "*.Cu" "*.Mask") (zone_connect 2))\n'
    txt+=f'''  (embedded_fonts no)
  (model "${{KIPRJMOD}}/libraries/models/{steppath.name}" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))
)
'''
    footpath=footdir/(c['name']+'.kicad_mod');footpath.write_text(txt)
    comp=cq.Compound.makeCompound(parts);bb=comp.BoundingBox()
    imported=cq.importers.importStep(str(steppath)).val()
    report=dict(c)
    report.update(provenance='Custom mechanical approximation; documented body/pin envelopes, illustrative screw heads/recesses/clamp geometry. Not manufacturer CAD.',pin_centres_mm=[[x,0] for x in pins],footprint_body_xy_mm=[[xmin,xmax],[-r,f]],mouth='+Y in footprint; -Y in STEP',step_bounds_mm=[[bb.xmin,bb.xmax],[bb.ymin,bb.ymax],[bb.zmin,bb.zmax]],valid=all(x.isValid() for x in parts) and imported.isValid(),solids=len(imported.Solids()),volume_mm3=imported.Volume(),step_sha256=hashlib.sha256(steppath.read_bytes()).hexdigest(),footprint_sha256=hashlib.sha256(footpath.read_bytes()).hexdigest(),pin_below_1p6_pcb_max_mm=c['lead']+.3-1.6)
    (assetdir/('DORABO_'+c['code']+'_mechanical_validation.json')).write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ('code','name','valid','solids','step_bounds_mm','footprint_body_xy_mm','pin_centres_mm')}))
