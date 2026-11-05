"""Repair two late-remapped notices without changing native allocations."""
import argparse
import copy
import hashlib
import json
from pathlib import Path

from executable_text_patch import Elf, encoded_text
from native_menu_install_plan import cstring
from notice_allocation_guard import enforce
from build_local import authoritative_font_metadata
from save_logo_overlay import validate_native_png_metadata
from inspect_iso import inventory

BASE = Path('work/output/0.1.61-title-credit-vwf-4x-candidate')
OUT = Path('work/output/0.1.62-adloaz-assets')
UI = Path('work/ui/dialogue/0.1.62')
SHA = '29c43b9e6a11b12b8c1f4977af1b4645b52885d95c2d52f47bb613a3dc70fd7b'
TEXT = {
    'field_notice_061_party_unlock': 'New Party Menu features unlocked.',
    'field_notice_047_07': 'Giroro, Tamama and Hei joined!',
}


def recover_movie():
    """Recover unchanged published bytes; no re-encoding or new timing claim."""
    manifest = json.loads((BASE / 'manifest.en.json').read_text())
    scope = manifest['prologue_movie_translation_coverage']
    iso = Path(manifest['iso_path'])
    expected_iso = '154eba01e36a83d9dac00ae8f5d93d8473e7c5310a398b7942a83c68f2fc5674'
    digest = hashlib.sha256()
    with iso.open('rb') as stream:
        for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            digest.update(chunk)
    if digest.hexdigest() != expected_iso:
        raise ValueError('Published .61 source ISO differs')
    review = Path(scope['reviewed_candidate_report'])
    if sha(review.read_bytes()) != '69bf3c4c8c133011f45c4dbb9b8261a3510f3eb02ad0b0588d8e0011b8e81ce6':
        raise ValueError('Historical movie review differs')
    reviewed = json.loads(review.read_text())
    entry = next(row for row in inventory(iso) if row['path'] == scope['asset'])
    with iso.open('rb') as stream:
        stream.seek(entry['offset']); data = stream.read(entry['size'])
    expected_movie = 'c2f6dbaa03b713c42ffad7e60c66f8664ea6d1def5bd82513fd75adb076d5946'
    if sha(data) != expected_movie or reviewed['candidate_sha256'] != expected_movie:
        raise ValueError('Inherited movie bytes differ')
    proof = dict(schema_version=1, status='standalone_movie_written_runtime_unverified',
        source_sha256=scope['source_sha256'], candidate_sha256=expected_movie,
        candidate_bytes=len(data), review_path=str(review),
        review_sha256=scope['reviewed_candidate_report_sha256'],
        full_pc_timing=reviewed['full_pc_timing'], archive_integration=dict(asset=scope['asset']),
        recovery_method='Byte-exact extraction from published .61 ISO; historical timing/review inherited, no re-encoding',
        recovered_from_iso_sha256=expected_iso, native_playback_verified=False)
    movie = OUT / 'HPMOVE03.PMF'; sidecar = OUT / 'HPMOVE03.PMF.en.json'
    if movie.exists() or sidecar.exists():
        raise ValueError('Fresh recovered movie output required')
    movie.write_bytes(data)
    sidecar.write_text(json.dumps(proof, indent=2) + '\n')
    return sha(sidecar.read_bytes())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build():
    incoming = (BASE / 'EBOOT.BIN').read_bytes()
    if sha(incoming) != SHA:
        raise ValueError('Frozen .61 executable differs')
    old = json.loads((BASE / 'manifest.en.json').read_text())['setup_patch']
    report = copy.deepcopy(old)
    elf = Elf(incoming)
    output = bytearray(incoming)
    patches, allowed = [], set()
    replacements = {}
    for row in report['field_labels_047']['notices']:
        if row['id'] not in TEXT:
            continue
        text = '{1A}5' + TEXT[row['id']] + '{12}{0E}'
        before = cstring(elf, row['target_payload_rva'])
        target = encoded_text(text, 'ascii') + b'\0'
        if len(target) > len(before) or len(TEXT[row['id']]) * 13 > row['available_width_px']:
            raise ValueError('Replacement exceeds original byte slot or conservative width')
        at = elf.file_offset(row['target_payload_rva'], len(before))
        output[at:at + len(before)] = target + bytes(len(before) - len(target))
        allowed.update(range(at, at + len(before)))
        patches.append(dict(id=row['id'], rva=row['target_payload_rva'], file_offset=at,
                            old_bytes=len(before), new_bytes=len(target),
                            old_sha256=sha(before), new_sha256=sha(target), target=text,
                            conservative_width_px=len(TEXT[row['id']]) * 13))
        row.update(target=text, target_payload_bytes=len(target), added_layout_line_breaks=0,
                   conservative_line_widths_px=[len(TEXT[row['id']]) * 13])
        for key in ('native_advance_px_with_dynamic_bound', 'line_widths_px'):
            row.pop(key, None)
        replacements[row['id']] = copy.deepcopy(row)
    if len(patches) != len(TEXT):
        raise ValueError('Missing notice replacement')
    # Update duplicated current metadata, retaining the historical model scope.
    report['database_notice_061']['new_notices'] = [
        replacements.get(row['id'], row) for row in report['database_notice_061']['new_notices']]
    for placement in report['field_labels_047']['placements']:
        start = elf.file_offset(placement['rva'], placement['bytes'])
        if any(n in allowed for n in range(start, start + placement['bytes'])):
            placement['sha256'] = sha(output[start:start + placement['bytes']])
        if placement['name'] == 'field_notice_helper':
            at = elf.file_offset(report['database_notice_061']['helper_rva'],
                                 report['database_notice_061']['allocation_bytes'])
            blob = output[at:at + report['database_notice_061']['allocation_bytes']]
            placement['sha256'] = sha(blob)
            report['database_notice_061']['allocation_sha256'] = sha(blob)
    for chunk in report['native_tail_compaction']['chunks']:
        chunk['output_sha256'] = sha(output[chunk['file_offset']:chunk['file_offset'] + chunk['bytes']])
    output = bytes(output)
    if len(output) != len(incoming) or any(a != b and n not in allowed
                                         for n, (a, b) in enumerate(zip(incoming, output))):
        raise ValueError('Unselected executable bytes changed')
    if Elf(output).ph != elf.ph or Elf(output).relocs != elf.relocs:
        raise ValueError('Loaded extents or relocations changed')
    report.update(version='0.1.62', input_version='0.1.61', input_sha256=SHA,
                  output_sha256=sha(output), output_elf_sha256=sha(output),
                  elf_bytes=len(output), runtime_verified=False)
    report['notice_allocation_062'] = dict(patches=patches, loaded_growth_bytes=0,
        executable_code_exact=True, original_relocations_exact=True,
        outside_payload_slots_exact=True, native_transition_verified=False)
    report['notice_allocation_guard'] = enforce(output, report)
    authoritative_font_metadata(output, report)
    validate_native_png_metadata(output, report)
    return output, report


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--write', action='store_true'); args = ap.parse_args()
    data, report = build()
    if args.write:
        if OUT.exists():
            raise ValueError('Fresh preparation output required')
        OUT.mkdir(parents=True); UI.mkdir(parents=True, exist_ok=True)
        (OUT / 'EBOOT.BIN').write_bytes(data)
        (OUT / 'executable.en.json').write_text(json.dumps(report, indent=2) + '\n')
        (UI / 'preparation.en.json').write_text(json.dumps(report['notice_allocation_062'], indent=2) + '\n')
        print('Recovered prologue proof SHA256: ' + recover_movie())
    print(json.dumps(report['notice_allocation_guard'], indent=2))


if __name__ == '__main__':
    main()
