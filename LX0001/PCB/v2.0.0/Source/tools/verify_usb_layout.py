"""Check saved USB routing, physical contacts, skew and filled reference copper.

Run with KiCad Python. This tool reads the board without modifying or refilling
it. Its results describe CAD geometry, not measured USB impedance or compliance.
"""
from pathlib import Path
import argparse
import hashlib
import heapq
import json
import math
import pcbnew as p

root = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--board', type=Path, default=root / 'Source/LX0001.kicad_pcb')
parser.add_argument('--output', type=Path, default=root / 'Export/Validation/usb-layout.json')
args = parser.parse_args()
board_hash = hashlib.sha256(args.board.read_bytes()).hexdigest()
b = p.LoadBoard(str(args.board))
fps = {f.GetReference(): f for f in b.GetFootprints()}
issues = []
expected_positions = {
    'J1': [2.5, 5.25, -90], 'U2': [9.1, 3.3, 90],
    'U1': [22.2, 10, 0], 'R3': [24.2, 14.95, 180], 'R4': [27.36, 14.95, 180],
}
assert set(expected_positions) <= set(fps), 'Required USB/core footprints missing'
positions = {}
for ref, expected in expected_positions.items():
    f = fps[ref]
    actual = [p.ToMM(f.GetPosition().x), p.ToMM(f.GetPosition().y), f.GetOrientationDegrees()]
    positions[ref] = {'position_rotation': actual, 'layer': p.LayerName(f.GetLayer())}
    if f.GetLayer() != p.F_Cu or any(abs(actual[i] - expected[i]) > 1e-5 for i in [0, 1]) or abs((actual[2] - expected[2] + 180) % 360 - 180) > 1e-5:
        issues.append({'type': 'physical_placement', 'reference': ref, 'expected': expected, 'actual': positions[ref]})

expected_pins = {
    'J1': {'A6': 'USB_DP_CONN', 'A7': 'USB_DM_CONN', 'B6': 'USB_DP_CONN', 'B7': 'USB_DM_CONN'},
    'U2': {'1': 'USB_DM_CONN', '2': 'GND', '3': 'USB_DP_CONN', '4': 'USB_DP_CONN', '5': 'USB_5V', '6': 'USB_DM_CONN'},
    'R3': {'1': 'USB_DM_CONN', '2': 'USB_DM'},
    'R4': {'1': 'USB_DP_CONN', '2': 'USB_DP'},
    'U1': {'25': 'USB_DM', '26': 'USB_DP'},
}
pads = {}
pin_report = {}
for ref, mapping in expected_pins.items():
    pin_report[ref] = {}
    for number, net in mapping.items():
        found = [pad for pad in fps[ref].Pads() if pad.GetNumber() == number]
        assert len(found) == 1, (ref, number, 'Expected one physical pad')
        pad = found[0]
        pads[(ref, number)] = pad
        pin_report[ref][number] = {'net': pad.GetNetname(), 'position_mm': list(p.ToMM(pad.GetPosition()))}
        if pad.GetNetname() != net or not pad.IsOnLayer(p.F_Cu):
            issues.append({'type': 'pin_mapping', 'reference': ref, 'pad': number, 'expected_net': net, 'actual': pin_report[ref][number]})
# The connector is on the left input edge, with the physical mating contacts
# progressing in this order on its rear solder row. Both plug orientations
# must preserve D+/D-, including the short duplicate-contact branches.
contact_positions = {'A6': [6.175, 5.0], 'A7': [6.175, 5.5], 'B6': [6.175, 6.0], 'B7': [6.175, 4.5]}
for number, xy in contact_positions.items():
    if math.dist(pin_report['J1'][number]['position_mm'], xy) > 1e-5:
        issues.append({'type': 'connector_contact_orientation', 'pad': number, 'expected_position_mm': xy})
if fps['R3'].GetValue() != '22' or fps['R4'].GetValue() != '22':
    issues.append({'type': 'series_resistors', 'expected_ohms': 22})

graphs = {}
signal_vias = []
net_geometry = {}
for net in ['USB_DM_CONN', 'USB_DP_CONN', 'USB_DM', 'USB_DP']:
    tracks = [t for t in b.GetTracks() if t.GetNetname() == net and not isinstance(t, p.PCB_VIA)]
    vias = [t for t in b.GetTracks() if t.GetNetname() == net and isinstance(t, p.PCB_VIA)]
    expected_vias = 2 if net.endswith('_CONN') else 0
    if len(vias) != expected_vias:
        issues.append({'type': 'signal_via_count', 'net': net, 'expected': expected_vias, 'actual': len(vias)})
    nodes = set()
    for t in tracks:
        assert not isinstance(t, p.PCB_ARC), 'USB centerline measurement currently requires straight segments'
        if t.GetLayer() not in [p.F_Cu, p.B_Cu]:
            issues.append({'type': 'unexpected_signal_layer', 'net': net, 'uuid': t.m_Uuid.AsString()})
        if t.GetLayer() == p.B_Cu and abs(p.ToMM(t.GetWidth()) - .3) > 1e-6:
            issues.append({'type': 'bottom_pair_width', 'net': net, 'uuid': t.m_Uuid.AsString()})
        nodes.add((t.GetLayer(), t.GetStart().x, t.GetStart().y))
        nodes.add((t.GetLayer(), t.GetEnd().x, t.GetEnd().y))
    for pad in pads.values():
        if pad.GetNetname() == net:
            nodes.add((p.F_Cu, pad.GetPosition().x, pad.GetPosition().y))
    for via in vias:
        xy = via.GetPosition()
        if via.GetDrillValue() != p.FromMM(.3) or via.GetWidth(p.F_Cu) < p.FromMM(.45) or not all(via.IsOnLayer(layer) for layer in [p.F_Cu, p.In1_Cu, p.In2_Cu, p.B_Cu]):
            issues.append({'type': 'signal_via_geometry', 'net': net, 'uuid': via.m_Uuid.AsString()})
        nodes.add((p.F_Cu, xy.x, xy.y))
        nodes.add((p.B_Cu, xy.x, xy.y))
        signal_vias.append(via)
    graph = {node: [] for node in nodes}
    for t in tracks:
        ax, ay, zx, zy = t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y
        dx, dy = zx - ax, zy - ay
        length = math.hypot(dx, dy)
        if not length:
            continue
        on_segment = []
        for node in nodes:
            if node[0] != t.GetLayer():
                continue
            fraction = ((node[1] - ax) * dx + (node[2] - ay) * dy) / (length * length)
            perpendicular = abs((node[1] - ax) * dy - (node[2] - ay) * dx) / length
            if -1e-8 <= fraction <= 1 + 1e-8 and perpendicular <= 2:
                on_segment.append((fraction, node))
        on_segment.sort()
        for (_, v), (_, w) in zip(on_segment, on_segment[1:]):
            distance = math.dist(v[1:], w[1:]) / p.FromMM(1)
            graph[v].append((w, distance))
            graph[w].append((v, distance))
    for via in vias:
        xy = via.GetPosition()
        v, w = (p.F_Cu, xy.x, xy.y), (p.B_Cu, xy.x, xy.y)
        graph[v].append((w, 0))
        graph[w].append((v, 0))
    graphs[net] = graph
    net_geometry[net] = {'track_count': len(tracks), 'signal_via_count': len(vias), 'signal_via_positions_mm': [list(p.ToMM(v.GetPosition())) for v in vias]}

lengths = {}
continuity = []
cases = [
    ('DM_A', 'USB_DM_CONN', ('J1', 'A7'), ('R3', '1')),
    ('DP_A', 'USB_DP_CONN', ('J1', 'A6'), ('R4', '1')),
    ('DM_B', 'USB_DM_CONN', ('J1', 'B7'), ('R3', '1')),
    ('DP_B', 'USB_DP_CONN', ('J1', 'B6'), ('R4', '1')),
    ('DM_MCU', 'USB_DM', ('R3', '2'), ('U1', '25')),
    ('DP_MCU', 'USB_DP', ('R4', '2'), ('U1', '26')),
]
for name, net, start, end in cases:
    first, last = pads[start].GetPosition(), pads[end].GetPosition()
    source, target = (p.F_Cu, first.x, first.y), (p.F_Cu, last.x, last.y)
    graph = graphs[net]
    distances = {source: 0}
    queue = [(0, source)]
    while queue:
        cost, v = heapq.heappop(queue)
        if cost > distances[v] + 1e-10:
            continue
        for w, distance in graph.get(v, []):
            if cost + distance < distances.get(w, math.inf):
                distances[w] = cost + distance
                heapq.heappush(queue, (cost + distance, w))
    lengths[name] = distances.get(target)
    unreachable = []
    for (ref, number), pad in pads.items():
        if pad.GetNetname() == net and (p.F_Cu, pad.GetPosition().x, pad.GetPosition().y) not in distances:
            unreachable.append([ref, number])
    continuity.append({'path': name, 'net': net, 'source': start, 'target': end, 'connected': target in distances, 'unreachable_pads': unreachable})
    if target not in distances or unreachable:
        issues.append({'type': 'centerline_continuity', 'path': name, 'unreachable_pads': unreachable})
orientations = {}
for orientation in ['A', 'B']:
    if all(lengths[key] is not None for key in [f'DM_{orientation}', f'DP_{orientation}', 'DM_MCU', 'DP_MCU']):
        dm, dp = lengths[f'DM_{orientation}'] + lengths['DM_MCU'], lengths[f'DP_{orientation}'] + lengths['DP_MCU']
        orientations[orientation] = {'DM_mm': dm, 'DP_mm': dp, 'skew_mm': abs(dm - dp)}
        if abs(dm - dp) > 1.0:
            issues.append({'type': 'length_skew', 'orientation': orientation, 'maximum_mm': 1.0, 'actual_mm': abs(dm - dp)})

zones = [z for z in b.Zones() if not z.GetIsRuleArea() and z.GetNetname() == 'GND' and z.IsOnLayer(p.In2_Cu)]
assert zones, 'No saved In2 ground plane'
polys = [z.GetFilledPolysList(p.In2_Cu) for z in zones]
# KiCad rounds narrow filled copper around via antipads. Limit the exception
# to the signal via pad radius + plane clearance + half minimum fill width.
plane_clearance = max(p.ToMM(z.GetLocalClearance()) for z in zones)
half_fill_width = max(p.ToMM(z.GetMinThickness()) / 2 for z in zones)
antipads = [{'uuid': via.m_Uuid.AsString(), 'position_mm': list(p.ToMM(via.GetPosition())), 'allowed_radius_mm': p.ToMM(via.GetWidth(p.In2_Cu)) / 2 + plane_clearance + half_fill_width} for via in signal_vias]
samples = 0
allowed_samples = 0
gaps = []
for t in b.GetTracks():
    if isinstance(t, p.PCB_VIA) or t.GetLayer() != p.B_Cu or t.GetNetname() not in ['USB_DM_CONN', 'USB_DP_CONN']:
        continue
    ax, ay = p.ToMM(t.GetStart())
    zx, zy = p.ToMM(t.GetEnd())
    dx, dy = zx - ax, zy - ay
    length = math.hypot(dx, dy)
    if not length:
        continue
    steps = max(1, math.ceil(length / .05))
    for i in range(steps + 1):
        for offset in [-p.ToMM(t.GetWidth()) / 2, 0, p.ToMM(t.GetWidth()) / 2]:
            x, y = ax + dx * i / steps - offset * dy / length, ay + dy * i / steps + offset * dx / length
            samples += 1
            q = p.VECTOR2I(p.FromMM(x), p.FromMM(y))
            if not any(poly.Contains(q) for poly in polys):
                if any(math.dist((x, y), via['position_mm']) <= via['allowed_radius_mm'] + .002 for via in antipads):
                    allowed_samples += 1
                else:
                    gaps.append({'position_mm': [round(x, 6), round(y, 6)], 'lateral_offset_mm': offset, 'track_uuid': t.m_Uuid.AsString(), 'net': t.GetNetname()})
if not samples or gaps:
    issues.append({'type': 'ground_reference', 'samples': samples, 'unexpected_gap_count': len(gaps)})

report = {
    'board_sha256': board_hash,
    'checker_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    'pass': not issues,
    'issues': issues,
    'physical_footprints': positions,
    'physical_pin_mapping': pin_report,
    'connector_contact_order_checked': True,
    'series_resistors_ohms': 22,
    'signal_geometry': net_geometry,
    'continuity': continuity,
    'lengths_mm': lengths,
    'plug_orientations': orientations,
    'maximum_skew_mm': 1.0,
    'reference': {
        'layer': 'In2.Cu GND', 'signal_layer': 'B.Cu', 'along_step_max_mm': .05,
        'sampling': 'Trace centerline and both copper edges',
        'samples': samples, 'allowed_signal_via_antipad_samples': allowed_samples,
        'signal_via_antipads': antipads, 'unexpected_gaps': gaps,
        'zone_clearance_mm': plane_clearance,
    },
    'scope': 'Saved CAD geometry only. Reference sampling covers the B.Cu pair against In2.Cu GND; short F.Cu pad fanout is not an impedance-controlled claim. No measured impedance, USB compliance or assembled performance claim.',
    'length_model': 'Shortest routed copper centerline from each physical plug orientation to U1, including series-resistor approaches/exits. Equal resistor-body paths and equal two signal-via barrels are excluded. F/B crossings connect only through actual vias.',
}
assert hashlib.sha256(args.board.read_bytes()).hexdigest() == board_hash, 'Board changed during verification'
args.output.parent.mkdir(parents=True, exist_ok=True)
args.output.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({'pass': report['pass'], 'board_sha256': board_hash, 'plug_orientations': orientations, 'reference_samples': samples, 'unexpected_reference_gaps': len(gaps), 'issues': issues, 'output': str(args.output)}, indent=2))
assert report['pass'], 'USB layout verification failed; see report'
