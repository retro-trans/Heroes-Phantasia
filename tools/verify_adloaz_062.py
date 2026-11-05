"""Verify fixed notice data and unchanged selected assets inside the built ISO."""
import json
from pathlib import Path
from executable_text_patch import Elf, encoded_text
from inspect_iso import inventory
from native_menu_install_plan import cstring
from notice_allocation_guard import enforce
from prepare_adloaz_062 import BASE, OUT, UI, build, sha
from prepare_database_061 import read
from title_stamp import prepare, RESOURCE
from verify_database_061 import toc

ROOT = Path('work/output/0.1.62-title-credit-vwf-4x-candidate')


def main():
    m = json.loads((ROOT / 'manifest.en.json').read_text())
    data = (ROOT / 'EBOOT.BIN').read_bytes(); expected, report = build()
    if data != expected or sha(data) != m['output_elf_sha256']:
        raise ValueError('Built executable differs from guarded preparation')
    allocation = enforce(data, m['setup_patch'])
    if allocation != m['notice_allocation_guard']:
        raise ValueError('Manifest allocation audit differs')
    if m['version'] != '0.1.62' or m['config']['version'] != '0.1.62':
        raise ValueError('Build and title version differ')
    title, *_ = prepare(m['config'])
    selected = read(ROOT / 'HP.CPK', [RESOURCE, 'fld/event/d99.evt'])
    if selected[RESOURCE] != title:
        raise ValueError('Installed title stamp differs')
    if selected['fld/event/d99.evt'] != read(BASE / 'HP.CPK', ['fld/event/d99.evt'])['fld/event/d99.evt']:
        raise ValueError('Native event changed')
    old_toc, new_toc = toc(BASE / 'HP.CPK'), toc(ROOT / 'HP.CPK')
    changed = {a[0] for a, b in zip(old_toc, new_toc) if a != b}
    if len(old_toc) != len(new_toc) or changed != {RESOURCE}:
        raise ValueError('Unselected archive table entries changed')
    iso = Path(m['iso_path']); entries = {row['path']: row for row in inventory(iso)}
    with iso.open('rb') as stream:
        entry = entries['PSP_GAME/SYSDIR/EBOOT.BIN']; stream.seek(entry['offset'])
        if stream.read(entry['size']) != data:
            raise ValueError('Nested executable differs')
        entry = entries['PSP_GAME/USRDIR/MOVIE/HPMOVE03.PMF']; stream.seek(entry['offset'])
        if sha(stream.read(entry['size'])) != 'c2f6dbaa03b713c42ffad7e60c66f8664ea6d1def5bd82513fd75adb076d5946':
            raise ValueError('Published translated movie changed')
        cpk = entries['PSP_GAME/USRDIR/HP.CPK']
        row = next(row for row in new_toc if row[0] == RESOURCE)
        stream.seek(cpk['offset'] + row[2])
        if stream.read(row[1]['FileSize']) != title:
            raise ValueError('Nested title stamp differs')
    e = Elf(data)
    for patch in report['notice_allocation_062']['patches']:
        if cstring(e, patch['rva']) != encoded_text(patch['target'], 'ascii') + b'\0':
            raise ValueError('Installed notice differs')
    if not m['dialogue_layout_guard']['guard_passed']:
        raise ValueError('Mandatory dialogue corpus check failed')
    proof = dict(version='0.1.62', iso_sha256=m['iso_sha256'], executable_sha256=sha(data),
        native_event_unchanged=True, translated_prologue_byte_exact=True,
        title_version_verified_in_iso=True, unselected_archive_toc_rows_exact=len(new_toc)-1,
        only_two_notice_data_slots_changed=True, combat_code_and_data_unchanged=True,
        notice_allocation_guard=allocation, dialogue_layout_guard_passed=True)
    (UI / 'validation.en.json').write_text(json.dumps(proof, indent=2) + '\n')
    print(json.dumps({k: v for k, v in proof.items() if k != 'notice_allocation_guard'}, indent=2))


if __name__ == '__main__':
    main()
