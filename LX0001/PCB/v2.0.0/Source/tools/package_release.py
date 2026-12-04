"""Package checked v2 fabrication data; never changes CAD or declares qualification."""
from pathlib import Path
import collections
import csv
import datetime
import hashlib
import json
import re
import zipfile

root = Path(__file__).resolve().parents[2]
source = root / 'Source'
output = root / 'Export'
board = source / 'LX0001.kicad_pcb'
board_hash = hashlib.sha256(board.read_bytes()).hexdigest()
verification = json.loads((output / 'verification.json').read_text())
assert verification['source_sha256']['Source/LX0001.kicad_pcb'] == board_hash
assert verification['board_mm'] == [60, 20, 1.6]
for filename in ['drc.json', 'erc.json']:
    report = json.loads((output / filename).read_text())
    assert not any(report.get(key) for key in ['violations', 'unconnected_items', 'schematic_parity'])
    assert all(not sheet.get('violations') for sheet in report.get('sheets', []))
for relative, expected in verification['source_sha256'].items():
    assert hashlib.sha256((root / relative).read_bytes()).hexdigest() == expected, relative
for relative, expected in verification['export_sha256'].items():
    assert hashlib.sha256((output / relative).read_bytes()).hexdigest() == expected, relative
geometry = json.loads((output / 'manufacturing-geometry-check.json').read_text())
assert geometry['pass'] and geometry['board_sha256'] == board_hash
assert not geometry['via_in_paste_allowlist']
assert geometry['checker_sha256'] == hashlib.sha256((source / 'tools/verify_design.py').read_bytes()).hexdigest()
assert len(geometry['reviewed_component_pin_in_paste_features']) == 4
assert all(item['drill_reference'] == 'J1' and item['paste_layer'] == 'F.Paste' for item in geometry['reviewed_component_pin_in_paste_features'])
stackup = json.loads((output / 'Validation/four-layer-geometry.json').read_text())
assert stackup['pass'] and stackup['board_sha256'] == board_hash
mechanical = json.loads((output / 'assembled-export-verification.json').read_text())
assert mechanical['pcb_sha256'] == board_hash and mechanical['all_solids_valid'] and not mechanical['missing_models']
for relative, expected in mechanical['sha256'].items():
    assert hashlib.sha256((output / relative).read_bytes()).hexdigest() == expected, relative
renders = json.loads((output / 'render-verification.json').read_text())
assert renders['source_glb_sha256'] == mechanical['sha256']['LX0001-assembled.glb']
assert len(renders['render_sha256']) == 5
for relative, expected in renders['render_sha256'].items():
    assert hashlib.sha256((output / relative).read_bytes()).hexdigest() == expected, relative
visual_path = root / 'Assets/reviews/schematic-visual-review.json'
visual = json.loads(visual_path.read_text())
assert visual['board_sha256'] == board_hash and not visual['layout_findings']
assert visual['final_schematic_pdf_sha256'] == hashlib.sha256((output / 'schematic.pdf').read_bytes()).hexdigest()
assert visual['all_final_pages_pixel_identical'] and len(visual['final_pdf_render_comparison']) == visual['pages'] == 13
for relative, expected in visual['source_sha256'].items():
    assert hashlib.sha256((source / relative).read_bytes()).hexdigest() == expected, relative
for stem in ['current', 'usb', 'tvs']:
    results = json.loads((output / f'current-path-model/{stem}-copper-results.json').read_text())
    mesh_path = output / f'current-path-model/{stem}-copper-mesh.json'
    mesh = json.loads(mesh_path.read_text())
    assert results['successful'] and results['board_sha256'] == board_hash == mesh['board_sha256']
    assert results['solver_sha256'] == hashlib.sha256((source / 'tools/current_stack_solve.py').read_bytes()).hexdigest()
    assert results['mesh_sha256'] == hashlib.sha256(mesh_path.read_bytes()).hexdigest()
    assert mesh['rasterizer_sha256'] == hashlib.sha256((source / 'tools/current_path_mesh.py').read_bytes()).hexdigest()
    assert mesh['shape'][0] == 4 and mesh['copper_thickness_um'] == [35, 15.2, 15.2, 35]
assert 'PCB SHA256: ' + board_hash in (source / 'current_path_review.txt').read_text()
parts = json.loads((source / 'parts.json').read_text())
fitted = {part['ref']: part for part in parts if part.get('lcsc') and not part.get('dnp')}
assert fitted['U1']['value'] == 'ESP32-S3FH4R2' and 'U10' not in fitted
assert fitted['J2']['lcsc'] == 'C395878' and fitted['J3']['lcsc'] == 'C395880' and 'J4' not in fitted
costs = json.loads((output / 'component-costs-summary.json').read_text())
assert costs['fitted_parts_per_board'] == len(fitted) and costs['complete_prices']
assert {part['ref']: part['lcsc'] for part in costs['fitted_manifest']} == {ref: part['lcsc'] for ref, part in fitted.items()}
for relative, expected in costs['source_parts_hashes_sha256'].items():
    assert hashlib.sha256((source / relative).read_bytes()).hexdigest() == expected, relative
positions = json.loads((source / 'placement.json').read_text())
rows = list(csv.DictReader((output / 'JLCPCB-CPL.csv').open()))
assert {row['Designator'] for row in rows} == set(fitted) and len(rows) == len(fitted)
for row in rows:
    x, y, angle, side = positions[row['Designator']]
    assert abs(float(row['Mid X']) - x) < 1e-5 and abs(float(row['Mid Y']) - (20-y)) < 1e-5, row
    assert abs((float(row['Rotation']) - angle + 180) % 360 - 180) < 1e-5 and row['Layer'] == side, row
    assert 0 < float(row['Mid X']) < 60 and 0 < float(row['Mid Y']) < 20
bom = list(csv.DictReader((output / 'JLCPCB-BOM.csv').open()))
bom_refs = set()
for row in bom:
    refs = row['Designator'].split(',')
    assert len(refs) == int(row['Quantity'])
    for ref in refs:
        assert ref not in bom_refs
        assert fitted[ref]['lcsc'] == row['LCSC Part #'] and fitted[ref]['footprint'] == row['Footprint'] and fitted[ref]['value'] == row['Comment']
        bom_refs.add(ref)
assert bom_refs == set(fitted)
with zipfile.ZipFile(output / 'LX0001-v2.0.0-Gerbers.zip') as archive:
    assert set(archive.namelist()) == {path.name for path in (output / 'Gerbers').iterdir()}
    for path in (output / 'Gerbers').iterdir():
        assert archive.read(path.name) == path.read_bytes()
edge = (output / 'Gerbers/LX0001-Edge_Cuts.gm1').read_text()
points = [(int(x)/1e6, int(y)/1e6) for x, y in re.findall(r'X(-?\d+)Y(-?\d+)D0[12]', edge)]
assert set(points) == {(0, 0), (0, 20), (60, 0), (60, 20)}
drill_sizes = {name: float(size) for name, size in re.findall(r'^T(\d+)C([\d.]+)$', (output / 'Gerbers/LX0001-PTH.drl').read_text(), re.M)}
assert min(drill_sizes.values()) == .3 and 1.2 in drill_sizes.values()
assert (output / 'JLCPCB-order-settings.txt').read_bytes() == (source / 'fabrication-intent.txt').read_bytes()
release_check = {
    'revision': 'v2.0.0', 'board_sha256': board_hash, 'board_mm': [60, 20, 1.6],
    'fitted_parts': len(fitted), 'bom_lines': len(bom),
    'assembly_faces': dict(collections.Counter(row['Layer'] for row in rows)),
    'minimum_drill_mm': .3, 'terminal_drill_mm': 1.2,
    'zero_DRC_ERC_and_parity_findings': True, 'independent_drill_paste_check_pass': True,
    'BOM_CPL_match_fitted_parts': True, 'gerber_archive_matches_directory': True,
    'current_models_match_final_board': True, 'mechanical_models_match_final_board': True,
    'hardware_qualified': False,
}
(output / 'Validation/release-check.json').write_text(json.dumps(release_check, indent=2) + '\n')
names = [
    'LX0001-v2.0.0-Gerbers.zip', 'JLCPCB-BOM.csv', 'JLCPCB-CPL.csv', 'JLCPCB-order-settings.txt',
    'README.txt', 'schematic.pdf', 'assembly-top.svg', 'assembly-top.png', 'assembly-bottom.svg', 'assembly-bottom.png',
    'verification.json', 'drc.json', 'erc.json', 'connection-check.txt', 'manufacturing-geometry-check.json',
    'Validation/four-layer-geometry.json', 'Validation/release-check.json',
    'current-path-model/current-copper-results.json', 'current-path-model/usb-copper-results.json', 'current-path-model/tvs-copper-results.json',
    'assembled-export-verification.json', 'render-verification.json',
    'component-costs.csv', 'component-costs-summary.json',
]
files = {name: output / name for name in names}
files['Validation/schematic-visual-review.json'] = visual_path
for name in ['first-article-validation.txt', 'current_path_review.txt', 'firmware-interface.txt', 'mechanical.json', 'connector-models.json']:
    files[name] = source / name
files['FH4R2-package-verification.json'] = source / 'libraries/models/FH4R2-package-verification.json'
assert all(path.is_file() for path in files.values()), [str(path) for path in files.values() if not path.is_file()]
manifest = {
    'revision': '2.0.0', 'board_sha256': board_hash,
    'generated_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'status': 'Checked fabrication data; new revision unbuilt; first-article qualification remains',
    'files': {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in files.items()},
}
(output / 'release-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
with zipfile.ZipFile(output / 'LX0001-v2.0.0-JLCPCB.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
    for name, path in files.items():
        archive.write(path, name)
    archive.write(output / 'release-manifest.json', 'release-manifest.json')
with zipfile.ZipFile(output / 'LX0001-v2.0.0-JLCPCB.zip') as archive:
    assert archive.testzip() is None
    for name, expected in manifest['files'].items():
        assert hashlib.sha256(archive.read(name)).hexdigest() == expected, name
assert hashlib.sha256(board.read_bytes()).hexdigest() == board_hash
print(json.dumps(release_check, indent=2))
print(output / 'LX0001-v2.0.0-JLCPCB.zip')
