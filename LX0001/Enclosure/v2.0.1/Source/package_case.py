"""Package only mutually consistent, verified enclosure exports."""
from pathlib import Path
from hashlib import sha256
import json
import re
import zipfile

root = Path(__file__).resolve().parents[3]
case = root / 'Enclosure/v2.0.1/Export/Case'
build = json.loads((case / 'verification.json').read_text())
assert build['layout_approved'], 'PCB layout approval is required for release'
assert build['pcb_reference_available'] and not build['final_pcb_overlay_required'], 'Draft geometry cannot be released'
assert build['coordinates']['pcb_reference_transform_determinant'] == 1

mechanical = json.loads((case / 'Validation/mechanical-review.json').read_text())
assert mechanical['physical_handedness']['pass']
assert mechanical['results']['nominal_collision_check_pass']
assert mechanical['underside_supports']['coplanar_seats'] == 6
assert len(mechanical['port_review']['wire_entries']) == 6
assert all(entry['overlap_mm3']<1e-7 for entry in mechanical['port_review']['wire_entries'])
for filename, digest in mechanical['source_hashes_sha256'].items():
    assert sha256((root / filename).read_bytes()).hexdigest() == digest, filename

sketchup = json.loads((case / 'sketchup-verification.json').read_text())
reference = sketchup['pcb_reference_preparation']
for key in ['source', 'preview']:
    assert sha256((case / reference[key + '_file']).read_bytes()).hexdigest() == reference[key + '_sha256']
assert reference['retained_facets_unchanged'] and reference['conservative_surface_deviation_bound_mm'] <= .02
assert reference['source_script_sha256'] == sha256((root / 'Enclosure/v2.0.1/Source/prepare_sketchup_reference.py').read_bytes()).hexdigest()
surface = sketchup['sdk_reference_surface_review']
assert surface['pass'] and surface['source_sha256'] == sha256((case / surface['source_file']).read_bytes()).hexdigest()
assert surface['source_script_sha256'] == sha256((root / 'Enclosure/v2.0.1/Source/verify_sketchup_surface.py').read_bytes()).hexdigest()
for model in surface['models']:
    assert model['pass'] and sha256((case / model['sdk_mesh']).read_bytes()).hexdigest() == model['sdk_mesh_sha256']
    assert all(side['conservative_surface_deviation_bound_mm'] <= .02 for side in model['bidirectional_surface_comparison'])
for filename, digest in sketchup['source_stl_sha256'].items():
    assert sha256((case / filename).read_bytes()).hexdigest() == digest, filename
for model in sketchup['models']:
    assert model['saved_and_reloaded'] and model['unchanged_face_edge_counts_and_bounds']
    assert sha256((case / model['file']).read_bytes()).hexdigest() == model['sha256']
for filename, record in sketchup['renders'].items():
    assert sha256((case / filename).read_bytes()).hexdigest() == record['sha256'], filename

slicing = json.loads((case / 'Validation/slice-verification.json').read_text())
assert not slicing['supports_enabled']
for name, part in slicing['parts'].items():
    assert sha256((case / (name + '.stl')).read_bytes()).hexdigest() == part['stl_sha256']
    assert not part['whole_floating_islands'] and not part['slicer_warning']

portable = json.loads((case / 'Validation/portable-3mf.json').read_text())
assert sha256((case / portable['file']).read_bytes()).hexdigest() == portable['sha256']
assert portable['bambu_cli_import']['succeeded']
for name, part in portable['models'].items():
    assert sha256((case / (name + '.stl')).read_bytes()).hexdigest() == part['stl_sha256']

orientation = json.loads((case / 'orientation-check.json').read_text())
assert sha256((root / orientation['pcb_source']).read_bytes()).hexdigest() == orientation['pcb_source_sha256']
assert sha256((case / orientation['base_source']).read_bytes()).hexdigest() == orientation['base_source_sha256']
assert sha256((case / 'orientation-check.png').read_bytes()).hexdigest() == orientation['image_sha256']
assert sha256((case/'case-base.png').read_bytes()).hexdigest() == orientation['base_view_sha256']
assert orientation['pad_centers_drawing_xy_mm'] == build['parameters']['support_pad_centers_mm']

for target in re.findall(r'\]\(([^)]+)\)', (case / 'README.md').read_text()):
    assert (case / target).exists(), target
files = sorted(f for f in case.rglob('*') if f.is_file()
               and not any(part.startswith('.') for part in f.relative_to(case).parts)
               and f.name != 'SHA256SUMS.txt')
manifest = case / 'SHA256SUMS.txt'
manifest.write_text(''.join(sha256(f.read_bytes()).hexdigest() + '  ' +
                            str(f.relative_to(case)) + '\n' for f in files))
archive = case.parent / 'LX0001-v2.0.1-case.zip'
with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for f in files + [manifest]:
        z.write(f, Path('LX0001-case') / f.relative_to(case))
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    for f in files + [manifest]:
        assert z.read(str(Path('LX0001-case') / f.relative_to(case))) == f.read_bytes()
print(f'Verified and packaged {len(files) + 1} files: {archive}')
