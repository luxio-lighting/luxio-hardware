"""Verify exported connectivity and independent drill/paste geometry without changing CAD.

The geometric check tests physical drill shapes against F.Paste/B.Paste
apertures irrespective of net. It therefore catches same-net via-in-pad and
paste-only exposed-pad windows. No via-in-paste exceptions are permitted.
All 77 fitted components must be mounted on F.Cu, with no B.Paste objects.
Bottom test pads and through-hole copper/drills are allowed.
"""
import argparse
from pathlib import Path
import datetime
import hashlib
import json
import xml.etree.ElementTree as ET
import pcbnew as p

root = Path(__file__).resolve().parents[2]
src = root / 'Source'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--board', type=Path, default=src / 'LX0001.kicad_pcb')
parser.add_argument('--reports-dir', type=Path, default=root / 'Export')
parser.add_argument('--geometry-only', action='store_true')
parser.add_argument('--minimum-via-paste-clearance-mm', type=float, default=0.10)
args = parser.parse_args()
assert args.minimum_via_paste_clearance_mm >= 0
out = args.reports_dir
out.mkdir(parents=True, exist_ok=True)
board_bytes = args.board.read_bytes()
b = p.LoadBoard(str(args.board))
geometry_errors = []
apertures = []
keep = []
parts = json.loads((src / 'parts.json').read_text())
fitted = {part['ref']: part for part in parts if part.get('lcsc') and not part.get('dnp')}
footprints_by_ref = {footprint.GetReference(): footprint for footprint in b.GetFootprints()}
fitted_off_top = []
missing_fitted = []
if len(fitted) != 77:
    geometry_errors.append({'type': 'unexpected_fitted_component_count', 'expected': 77, 'observed': len(fitted)})
for ref in sorted(fitted):
    footprint = footprints_by_ref.get(ref)
    if footprint is None:
        missing_fitted.append(ref)
        geometry_errors.append({'type': 'missing_fitted_footprint', 'reference': ref})
    elif footprint.GetLayer() != p.F_Cu:
        fitted_off_top.append(ref)
        geometry_errors.append({'type': 'fitted_component_not_on_top', 'reference': ref, 'layer': p.LayerName(footprint.GetLayer())})
# Inspect the actual footprint and front legend in board coordinates. A
# reversed independent terminal block can pass electrical parity and DRC.
terminal_checks = {}
for ref, code, angle, x, wire_x, key_y, pad_ys, nets in [
    ('J2', 'C395878', -90, 3.5, 1.4, 11.02, [13.345, 17.155], ['GND', 'DC_IN']),
    ('J3', 'C395880', 90, 56.5, 58.6, 18.04, [4.285, 8.095, 11.905, 15.715],
     ['GND', 'DATA16_OUT', 'DATA17_OUT', 'VSYS']),
]:
    fp = footprints_by_ref[ref]
    pads = sorted(fp.Pads(), key=lambda pad: pad.GetPosition().y)
    silk = [item for item in fp.GraphicalItems() if item.GetLayer() == p.F_SilkS]
    wire = [p.ToMM(item.GetPosition()) for item in silk if isinstance(item, p.PCB_TEXT) and item.GetText() == 'WIRE']
    keys = [item for item in silk if isinstance(item, p.PCB_SHAPE) and
            item.GetShape() == p.SHAPE_T_RECT and item.GetStart().y == p.FromMM(key_y)]
    if (fp.GetOrientationDegrees() != angle or fitted[ref]['lcsc'] != code or
            wire != [(wire_x, p.ToMM(fp.GetPosition().y))] or len(keys) != 2 or
            [p.ToMM(pad.GetPosition()) for pad in pads] != [(x, y) for y in pad_ys] or
            [pad.GetNetname() for pad in pads] != nets or
            any(pad.GetShape(p.F_Cu) != p.PAD_SHAPE_CIRCLE or pad.GetDrillSize().x != p.FromMM(1.2) for pad in pads)):
        geometry_errors.append({'type': 'terminal_orientation_or_pad_mismatch', 'reference': ref})
    terminal_checks[ref] = dict(lcsc=fitted[ref]['lcsc'], native_rotation_deg=fp.GetOrientationDegrees(),
                                wire_mark_mm=wire, key_count=len(keys), nets_top_to_bottom=[pad.GetNetname() for pad in pads])
bottom_paste_objects = []
for footprint in b.GetFootprints():
    for pad in footprint.Pads():
        if pad.IsOnLayer(p.B_Paste):
            bottom_paste_objects.append({'type': 'pad', 'reference': footprint.GetReference(), 'pad': pad.GetNumber(), 'uuid': pad.m_Uuid.AsString()})
        for layer in [p.F_Paste, p.B_Paste]:
            if not pad.IsOnLayer(layer):
                continue
            margin = pad.GetSolderPasteMargin(layer)
            clone = p.PAD(pad)
            keep.append(clone)
            shape_type = pad.GetShape(layer)
            old_size = pad.GetSize(layer)
            new_size = p.VECTOR2I(old_size.x + 2 * margin.x, old_size.y + 2 * margin.y)
            if new_size.x <= 0 or new_size.y <= 0:
                continue
            # Follow the published KiCad 10 paste-size rules on a detached pad.
            # Do not mistake GetEffectiveShape(F.Paste) for an expanded aperture:
            # that API alone returns the unadjusted pad geometry.
            if margin.x or margin.y:
                if shape_type in [p.PAD_SHAPE_CIRCLE, p.PAD_SHAPE_OVAL, p.PAD_SHAPE_RECT, p.PAD_SHAPE_ROUNDRECT]:
                    radius = pad.GetRoundRectCornerRadius(layer) if shape_type == p.PAD_SHAPE_ROUNDRECT else 0
                    ratio = pad.GetRoundRectRadiusRatio(layer) if shape_type == p.PAD_SHAPE_ROUNDRECT else 0
                    clone.SetSize(layer, new_size)
                    if shape_type == p.PAD_SHAPE_RECT and margin.x > 0:
                        clone.SetShape(layer, p.PAD_SHAPE_ROUNDRECT)
                        clone.SetRoundRectCornerRadius(layer, margin.x)
                    elif shape_type == p.PAD_SHAPE_ROUNDRECT:
                        if margin.x == margin.y:
                            clone.SetRoundRectCornerRadius(layer, max(0, radius + margin.x))
                        else:
                            clone.SetRoundRectRadiusRatio(layer, ratio)
                else:
                    geometry_errors.append({'type': 'unsupported_paste_margin_geometry', 'reference': footprint.GetReference(), 'pad': pad.GetNumber(), 'pad_uuid': pad.m_Uuid.AsString(), 'layer': p.LayerName(layer), 'shape': int(shape_type), 'margin_mm': [p.ToMM(margin.x), p.ToMM(margin.y)]})
                    continue
            shape = clone.GetEffectiveShape(layer)
            keep.append(shape)
            apertures.append({'shape': shape, 'uuid': pad.m_Uuid.AsString(), 'reference': footprint.GetReference(), 'number': pad.GetNumber(), 'net': pad.GetNetname(), 'layer': layer, 'attribute': int(pad.GetAttribute()), 'margin_mm': [p.ToMM(margin.x), p.ToMM(margin.y)]})
    for drawing in footprint.GraphicalItems():
        if drawing.GetLayer() == p.B_Paste:
            bottom_paste_objects.append({'type': 'footprint_graphic', 'reference': footprint.GetReference(), 'uuid': drawing.m_Uuid.AsString()})
        if drawing.GetLayer() in [p.F_Paste, p.B_Paste]:
            if not isinstance(drawing, p.PCB_SHAPE):
                geometry_errors.append({'type': 'unsupported_paste_graphic', 'uuid': drawing.m_Uuid.AsString(), 'reference': footprint.GetReference()})
                continue
            shape = drawing.GetEffectiveShape()
            keep.append(shape)
            apertures.append({'shape': shape, 'uuid': drawing.m_Uuid.AsString(), 'reference': footprint.GetReference(), 'number': '', 'net': '', 'layer': drawing.GetLayer(), 'attribute': None, 'margin_mm': [0, 0]})
for drawing in b.GetDrawings():
    if drawing.GetLayer() == p.B_Paste:
        bottom_paste_objects.append({'type': 'board_graphic', 'uuid': drawing.m_Uuid.AsString()})
    if drawing.GetLayer() in [p.F_Paste, p.B_Paste]:
        if not isinstance(drawing, p.PCB_SHAPE):
            geometry_errors.append({'type': 'unsupported_paste_graphic', 'uuid': drawing.m_Uuid.AsString(), 'reference': ''})
            continue
        shape = drawing.GetEffectiveShape()
        keep.append(shape)
        apertures.append({'shape': shape, 'uuid': drawing.m_Uuid.AsString(), 'reference': '', 'number': '', 'net': '', 'layer': drawing.GetLayer(), 'attribute': None, 'margin_mm': [0, 0]})
for zone in b.Zones():
    if zone.IsOnLayer(p.B_Paste):
        bottom_paste_objects.append({'type': 'zone', 'uuid': zone.m_Uuid.AsString()})
    if zone.IsOnLayer(p.F_Paste) or zone.IsOnLayer(p.B_Paste):
        geometry_errors.append({'type': 'unsupported_paste_zone', 'uuid': zone.m_Uuid.AsString()})
if bottom_paste_objects:
    geometry_errors.append({'type': 'bottom_paste_prohibited', 'objects': bottom_paste_objects})
assembly_policy = {
    'required_component_layer': 'F.Cu', 'expected_fitted_count': 77,
    'fitted_count': len(fitted), 'fitted_references': sorted(fitted),
    'missing_fitted_references': missing_fitted, 'fitted_off_top': fitted_off_top,
    'all_fitted_on_front_copper': len(fitted) == 77 and not missing_fitted and not fitted_off_top,
    'bottom_paste_object_count': len(bottom_paste_objects),
    'bottom_test_pads_and_through_holes_allowed': True,
}
holes = []
for track in b.GetTracks():
    if isinstance(track, p.PCB_VIA):
        holes.append({'item': track, 'kind': 'via', 'reference': '', 'number': '', 'hole_mm': [p.ToMM(track.GetDrillValue()), p.ToMM(track.GetDrillValue())]})
for footprint in b.GetFootprints():
    for pad in footprint.Pads():
        if pad.GetDrillSize().x > 0:
            holes.append({'item': pad, 'kind': 'plated_pad_hole' if pad.GetAttribute() == p.PAD_ATTRIB_PTH else 'unplated_pad_hole', 'reference': footprint.GetReference(), 'number': pad.GetNumber(), 'footprint_value': footprint.GetValue(), 'footprint_name': footprint.GetFPID().GetLibItemName(), 'hole_mm': [p.ToMM(pad.GetDrillSize().x), p.ToMM(pad.GetDrillSize().y)]})
reviewed_pin_in_paste = []
comparisons = 0
for hole in holes:
    item = hole['item']
    hole_shape = item.GetEffectiveHoleShape()
    for aperture in apertures:
        # This project uses through drills. Check the actual
        # drilled item's copper-layer span before comparing the opposite paste.
        copper_layer = p.F_Cu if aperture['layer'] == p.F_Paste else p.B_Cu
        if hole['kind'] == 'via' and not item.IsOnLayer(copper_layer):
            continue
        comparisons += 1
        clearance_iu = max(0, p.FromMM(args.minimum_via_paste_clearance_mm) - 1) if hole['kind'] == 'via' else 0
        if not hole_shape.Collide(aperture['shape'], clearance_iu):
            continue
        gap_iu = 0
        if clearance_iu and not hole_shape.Collide(aperture['shape'], 0):
            low_iu, high_iu = 0, clearance_iu
            while high_iu - low_iu > 1:
                middle_iu = (low_iu + high_iu) // 2
                if hole_shape.Collide(aperture['shape'], middle_iu):
                    high_iu = middle_iu
                else:
                    low_iu = middle_iu
            gap_iu = high_iu
        point = [p.ToMM(item.GetPosition().x), p.ToMM(item.GetPosition().y)]
        detail = {'type': 'via_paste_clearance_below_minimum' if hole['kind'] == 'via' and clearance_iu else 'drill_overlaps_paste_aperture', 'required_clearance_mm': args.minimum_via_paste_clearance_mm if hole['kind'] == 'via' else 0, 'measured_gap_mm': p.ToMM(gap_iu), 'drill_kind': hole['kind'], 'drill_uuid': item.m_Uuid.AsString(), 'drill_net': item.GetNetname(), 'drill_reference': hole['reference'], 'drill_pad': hole['number'], 'drill_position_mm': point, 'drill_size_mm': hole['hole_mm'], 'aperture_uuid': aperture['uuid'], 'aperture_reference': aperture['reference'], 'aperture_pad': aperture['number'], 'aperture_net': aperture['net'], 'paste_layer': p.LayerName(aperture['layer']), 'same_net': bool(item.GetNetname()) and item.GetNetname() == aperture['net']}
        # The four connector stakes are plated slotted component pins, not vias.
        # Their own F.Paste openings implement the documented DEALON pin-in-paste
        # mounting. This cannot waive a via or a hole crossing another aperture.
        expected_slots = {(1.425, 0.925): [0.8, 1.4], (1.425, 9.575): [0.8, 1.4], (5.625, 0.925): [0.8, 1.6], (5.625, 9.575): [0.8, 1.6]}
        own_connector_pip = hole['kind'] == 'plated_pad_hole' and hole['reference'] == 'J1' and hole['number'] == 'SH' and aperture['uuid'] == item.m_Uuid.AsString() and aperture['layer'] == p.F_Paste
        if own_connector_pip:
            position_key = tuple(round(value, 5) for value in point)
            if hole['footprint_value'] == 'USB-TYPE-C-018' and hole['footprint_name'] == 'USB_C_DEALON_USB_TYPE_C_018' and b.GetDesignSettings().GetBoardThickness() == p.FromMM(1.6) and position_key in expected_slots and hole['hole_mm'] == expected_slots[position_key] and not item.IsOnLayer(p.B_Paste) and item.IsOnLayer(p.F_Mask) and item.IsOnLayer(p.B_Mask) and item.GetNetname() == 'GND':
                detail['type'] = 'reviewed_component_pin_in_paste'
                detail['source'] = 'Assets/io/C2927038_footprint_notes.txt; DEALON manufacturer drawing Rev A'
                reviewed_pin_in_paste.append(detail)
                continue
        geometry_errors.append(detail)
if len(reviewed_pin_in_paste) != 4:
    geometry_errors.append({'type': 'unexpected_J1_pin_in_paste_geometry', 'expected': 4, 'observed': len(reviewed_pin_in_paste)})
assert hashlib.sha256(args.board.read_bytes()).hexdigest() == hashlib.sha256(board_bytes).hexdigest(), 'PCB changed during verification; rerun on a stable snapshot'
evidence = {'schema_version': 1, 'checked_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'board': str(args.board.resolve()), 'board_sha256': hashlib.sha256(board_bytes).hexdigest(), 'checker_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), 'kicad_version': p.GetBuildVersion(), 'method': 'Independent geometric intersection of each physical drill shape with each actual paste aperture, including pad rotation, inherited/local paste margins, paste-only aperture pads, both board faces and all net combinations. No CAD edits or DRC result reuse.', 'geometry_policy': 'Routing-via drills must clear paste by the configured minimum; a1nm numerical allowance accepts the nominal boundary. Other component holes are checked for overlap. Unsupported expanded custom/trapezoid/chamfered pads fail explicitly.', 'minimum_via_paste_clearance_mm': args.minimum_via_paste_clearance_mm, 'numerical_clearance_tolerance_mm': 0.000001, 'via_in_paste_allowlist': [], 'holes_checked': len(holes), 'vias_checked': sum(h['kind'] == 'via' for h in holes), 'paste_apertures_checked': len(apertures), 'pair_comparisons': comparisons, 'reviewed_component_pin_in_paste_features': reviewed_pin_in_paste, 'violations': geometry_errors, 'pass': not geometry_errors, 'primary_references': ['https://raw.githubusercontent.com/KiCad/kicad-source-mirror/10.0/pcbnew/plot_board_layers.cpp', 'https://docs.kicad.org/10.0/en/pcbnew/pcbnew.html#working-with-pads', 'https://jlcpcb.com/partdetail/C2927038']}
evidence['assembly_policy'] = assembly_policy
evidence['terminal_orientation'] = terminal_checks
(out / 'manufacturing-geometry-check.json').write_text(json.dumps(evidence, indent=2) + '\n')
lines = [('PASS' if not geometry_errors else 'FAIL') + ': independent drill / solder-paste geometry check.', f'Board: {args.board.resolve()}', f'SHA256: {evidence["board_sha256"]}', f'{len(holes)} drilled items ({evidence["vias_checked"]} vias), {len(apertures)} paste apertures, {comparisons} comparisons.', 'Via-in-paste allowlist: empty. Net equality does not suppress any intersection.', f'Minimum routing-via drill/paste clearance: {args.minimum_via_paste_clearance_mm:.3f} mm (1nm numerical allowance).', f'Reviewed connector pin-in-paste slots: {len(reviewed_pin_in_paste)}. These are J1 component stakes, not routing vias.', f'Violations: {len(geometry_errors)}.']
for violation in geometry_errors:
    lines.append(json.dumps(violation, sort_keys=True))
lines.append(f'Top-only assembly: {len(fitted)} fitted parts; {len(missing_fitted)} missing; {len(fitted_off_top)} off F.Cu; {len(bottom_paste_objects)} prohibited B.Paste objects. Bottom test pads and through holes are allowed.')
(out / 'manufacturing-geometry-check.txt').write_text('\n'.join(lines) + '\n')
print('\n'.join(lines))
if not args.geometry_only:
    netlist_path = root / 'Export' / 'netlist.xml'
    if not netlist_path.exists():
        message = 'NOT RUN: connectivity verification requires Export/netlist.xml from the schematic export. Independent geometry evidence was written separately.\n'
        (out / 'connection-check.txt').write_text(message)
        print(message)
        raise SystemExit(1)
    parts=json.loads((src/'parts.json').read_text());tree=ET.parse(netlist_path);netlist={}
    for n in tree.findall('.//nets/net'):
     for node in n.findall('node'):netlist[node.get('ref'),node.get('pin')]=n.get('name')
    fps={f.GetReference():f for f in b.GetFootprints()};errors=[];count=0
    for part in parts:
     ref=part['ref'];f=fps.get(ref)
     if f is None:errors.append(ref+' missing footprint');continue
     if f.GetValue()!=part['value']:errors.append(ref+' value mismatch')
     for pin,net in part['pins'].items():
      count+=1
      if netlist.get((ref,pin))!=net:errors.append(f'{ref}.{pin} schematic {netlist.get((ref,pin))}, expected {net}')
      pads=[a for a in f.Pads() if a.GetNumber()==pin]
      if not pads:errors.append(f'{ref}.{pin} missing pad')
      for a in pads:
       if a.GetNetname()!=net:errors.append(f'{ref}.{pin} PCB {a.GetNetname()}, expected {net}')
    byref={v['ref']:v for v in parts};u=byref['U1']['pins']
    for pin,net in {'5':'BOOT','22':'GPIO16','23':'GPIO17','24':'GPIO18_BUTTON','25':'USB_DM','26':'USB_DP','29':'VDD_SPI','57':'GND'}.items():
     if u.get(pin)!=net:errors.append('ESP32 physical pin mapping incorrect '+pin)
    assert byref['U1']['value']=='ESP32-S3FH4R2'
    assert not ({'U10','C110','R105','R110','R102'} & set(byref))
    assert all(pin not in u for pin in ['28','30','31','32','33','34','35','51'])
    assert byref['C108']['pins']=={'1':'VDD_SPI','2':'GND'}
    assert byref['C109']['pins']=={'1':'VDD_SPI','2':'GND'}
    assert byref['U1']['memory']['flash_bytes']==4194304
    assert byref['U1']['memory']['psram_bytes']==2097152
    assert byref['D4']['pins']=={'1':'BOOT','2':'GPIO18_BUTTON','3':'BUTTON_COMMON'}
    assert byref['J2']['pins']=={'1':'GND','2':'DC_IN'}
    assert byref['J3']['pins']=={'1':'VSYS','2':'DATA17_OUT','3':'DATA16_OUT','4':'GND'}
    assert 'J4' not in byref, 'v2 uses one four-position output connector'
    assert all(pin not in u for pin in ['6','7','9','10','11','27'])
    assert byref['U4']['value']=='TPS22965DSGR'
    assert byref['U4']['pins']=={'1':'USB_5V','2':'USB_5V','3':'USB_ENABLE','4':'USB_5V','5':'GND','6':'USB_SLEW','7':'USB_SWITCHED','8':'USB_SWITCHED','9':'GND'}
    assert byref['U8']['pins']['1']=='GND' and byref['U9']['pins']['1']=='GND'
    assert not ({'Q4','Q5','Q6','Q7','Q8'} & set(byref))
    assert byref['R1']['pins']=={'1':'CC1','2':'GND'} and byref['R2']['pins']=={'1':'CC2','2':'GND'}
    assert byref['U8']['pins']['5']=='+5V_DATA' and byref['U9']['pins']['5']=='+5V_DATA'
    assert fps['U1'].GetFPIDAsString()=='Core:ESP32_S3FH4R2_QFN56_7x7_EP5p7'
    ep=next(pad for pad in fps['U1'].Pads() if pad.GetNumber()=='57')
    assert ep.GetSize(p.F_Cu)==p.VECTOR2I(p.FromMM(5.7),p.FromMM(5.7))
    expected_thermal={(p.FromMM(x),p.FromMM(y)) for x in [20.8,22.2,23.6] for y in [8.6,10.0,11.4]}
    thermal=[track for track in b.GetTracks() if isinstance(track,p.PCB_VIA) and (track.GetPosition().x,track.GetPosition().y) in expected_thermal]
    assert len(thermal)==9
    assert all(via.GetNetname()=='GND' and via.GetDrillValue()==p.FromMM(.30) for via in thermal)
    assert b.GetCopperLayerCount()==4
    assert fps['J1'].GetLayer()==p.F_Cu
    assert (p.ToMM(fps['SW1'].GetPosition().x),p.ToMM(fps['SW1'].GetPosition().y))==(30.0,10.0)
    assert set(fps)==set(byref)|{'H1','H2'}
    for ref,pos in json.loads((src/'mechanical.json').read_text())['mounting_holes'].items():
     pos=tuple(pos)
     f=fps[ref];assert (p.ToMM(f.GetPosition().x),p.ToMM(f.GetPosition().y))==pos
     a=list(f.Pads());assert len(a)==1 and a[0].GetAttribute()==p.PAD_ATTRIB_NPTH and a[0].GetDrillSize().x==p.FromMM(2.2)
    r=f'{len(parts)} electrical footprints; 2 mounting holes; {count} mapped pins checked.\n'
    r+='PASS: schematic netlist, PCB and connection table agree.\n' if not errors else '\n'.join(errors)+'\n'
    r+='Pin-specific checks: ESP32-S3FH4R2/in-package 2MB PSRAM/4MB flash, two 5V outputs, isolated dual-pin button, wired/USB terminals.\n'
    (out/'connection-check.txt').write_text(r);print(r);assert not errors

raise SystemExit(1 if geometry_errors else 0)
