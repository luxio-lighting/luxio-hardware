"""Verify JLCPCB pin positions, wire faces and insertion marks from exported files."""
import csv
import hashlib
import json
import math
import re
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[2]
out = root / 'Export'
cpl = out / 'JLCPCB-CPL.csv'
with cpl.open() as stream:
    rows = {r['Designator']: r for r in csv.DictReader(stream)}
with zipfile.ZipFile(out / 'LX0001-v2.0.1-Gerbers.zip') as archive:
    copper = archive.read('LX0001-F_Cu.gtl').decode()
    silk = archive.read('LX0001-F_Silkscreen.gto').decode()
    drill = archive.read('LX0001-PTH.drl').decode().splitlines()
tools = {line.split('C')[0] for line in drill if re.fullmatch(r'T\d+C1\.20*', line)}
holes = set()
tool = None
for line in drill:
    if re.fullmatch(r'T\d+', line):
        tool = line
    elif tool in tools and re.fullmatch(r'X[.\d]+Y[.\d]+', line):
        holes.add(tuple(map(float, line[1:].split('Y'))))

report = {
    'board_sha256': hashlib.sha256((root / 'Source/LX0001.kicad_pcb').read_bytes()).hexdigest(),
    'cpl_sha256': hashlib.sha256(cpl.read_bytes()).hexdigest(),
    'checker_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    'method': 'Project supplier pins, tabs and wire face into the CPL. Match all six holes, copper nets and four insertion arrows in the Gerber ZIP. Coordinates in mm from bottom left.',
    'factory_confirmation_pending': True,
}
# At supplier zero the wire face is above the pin row and the keys are
# on the right. Pin offsets below are in supplier order, measured from
# the row centre. Use Cartesian +Y up, as in the plotted Gerbers.
for ref, code, uuid, edge, offsets, nets, arrow_y in [
    ('J2', 'C395878', '036530d5ee8b4af894d419a9777e86db', 0,
     [-1.905, 1.905], ['DC_IN', 'GND'], [7.18, 2.32]),
    ('J3', 'C395880', '11ddb14d91ae467eacf58ba4488d23b3', 60,
     [-5.715, -1.905, 1.905, 5.715], ['GND', 'DATA16_OUT', 'DATA17_OUT', 'VSYS'], [16.24, 3.76]),
]:
    row = rows[ref]
    x, y = float(row['Mid X']), float(row['Mid Y'])
    angle = math.radians(float(row['Rotation']))
    c, s = math.cos(angle), math.sin(angle)
    if row['Layer'] != 'Top' or abs(x - 3.5*s - edge) > 1e-5 or abs(c) > 1e-5:
        raise ValueError(f'{ref} must open at X={edge} mm on top. Check the supplier rotation.')
    contacts = []
    for number, (offset, net) in enumerate(zip(offsets, nets), 1):
        px, py = round(x + c*offset, 6), round(y + s*offset, 6)
        pad = len(nets) + 1 - number
        flash = f'%TO.P,{ref},{pad}*%\n%TO.N,{net}*%\nX{round(px*1e6)}Y{round(py*1e6)}D03*'
        if (px, py) not in holes or flash not in copper:
            raise ValueError(f'{ref} supplier pin {number} misses PCB pad {pad} ({net})')
        contacts.append(dict(supplier_pin=number, pcb_pad=pad, xy_mm=[px, py], net=net))
    for ay in arrow_y:
        tip = f'X{round((x-s*1.52)*1e6)}Y{round(ay*1e6)}'
        tail = f'X{round((x-s*2.76)*1e6)}Y{round(ay*1e6)}'
        if f'{tip}D02*\n{tail}D01*' not in silk and f'{tail}D02*\n{tip}D01*' not in silk:
            raise ValueError(f'{ref} missing insertion mark on wire side')
    report[ref] = dict(lcsc=code, library_url=f'https://lceda.cn/api/products/{code}/components?version=6.4.19.5',
                       footprint_uuid=uuid, cpl_degrees=float(row['Rotation']), mouth_x_mm=edge,
                       projecting_tabs='top' if s > 0 else 'bottom', contacts=contacts)
    print(f'{ref} {code} at {row["Rotation"]} degrees, wire face X={edge} mm, {len(contacts)} pins verified')

report['pass'] = True
(out / 'Validation/terminal-orientation.json').write_text(json.dumps(report, indent=2) + '\n')
