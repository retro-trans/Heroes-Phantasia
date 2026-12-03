"""Read back the reported fixes from the finished archive and disc image."""
import json
from pathlib import Path

from dialogue_layout_guard import sha
from executable_text_patch import Elf, encoded_text
from inspect_iso import inventory
from native_menu_install_plan import cstring
from notice_allocation_guard import enforce
from prepare_database_061 import read
from prepare_menu_labels_052 import ASSETS
from prepare_playtest_064 import BASE, EVENT, SERISH, UI, VERSION
from title_stamp import RESOURCE, prepare
from verify_database_061 import toc

ROOT = Path('work/output') / (VERSION + '-title-credit-vwf-4x-candidate')


def main():
    manifest = json.loads((ROOT / 'manifest.en.json').read_bytes())
    report = manifest['setup_patch']
    data = (ROOT / 'EBOOT.BIN').read_bytes()
    elf = Elf(data)
    if sha(data) != manifest['output_elf_sha256']:
        raise ValueError('Executable digest differs')
    notices = enforce(data, report)
    if notices != manifest['notice_allocation_guard'] or notices['notices'] != 17:
        raise ValueError('Installed Episode 2 notice table differs')
    scopes = report['playtest_064']
    for row in scopes['menu']:
        if elf.word(row['slot']) != row['rva'] or cstring(elf, row['rva']) != encoded_text(row['target'], 'ascii') + b'\0':
            raise ValueError('Installed menu string differs: ' + row['target'])
    if cstring(elf, elf.word(0x94860)) != b'Knowledge\0' or cstring(elf, 0x16fa850) != b'Knowledge\0':
        raise ValueError('Previously installed Knowledge translations differ')
    assets = (*ASSETS, *SERISH)
    cpk = ROOT / 'HP.CPK'
    actual = read(cpk, [*assets, RESOURCE, EVENT])
    before = toc(BASE / 'HP.CPK')
    after = toc(cpk)
    if len(before) != len(after) or {a[0] for a, b in zip(before, after) if a != b} != {*assets, RESOURCE}:
        raise ValueError('Unselected CPK entries changed')
    if sha(actual.pop(EVENT)) != scopes['party_notice']['event_sha256']:
        raise ValueError('Original field event changed')
    for name in assets:
        if sha(actual[name]) != scopes[name]['sha256']:
            raise ValueError('Installed resource differs: ' + name)
    title, *_ = prepare(manifest['config'])
    if manifest['version'] != VERSION or title != actual[RESOURCE]:
        raise ValueError('Title version or bytes differ')
    iso = Path(manifest['iso_path'])
    index = {row['path']: row for row in inventory(iso)}
    with iso.open('rb') as stream:
        row = index['PSP_GAME/SYSDIR/EBOOT.BIN']
        stream.seek(row['offset'])
        if stream.read(row['size']) != data:
            raise ValueError('Nested executable differs')
        offset = index['PSP_GAME/USRDIR/HP.CPK']['offset']
        for name, metadata, at in after:
            if name in actual:
                stream.seek(offset + at)
                if stream.read(metadata['FileSize']) != actual[name]:
                    raise ValueError('Nested asset differs: ' + name)
    if iso.stat().st_size != manifest['iso_bytes'] or not manifest['dialogue_layout_guard']['guard_passed']:
        raise ValueError('ISO extent or dialogue guard differs')
    proof = dict(version=VERSION, sha256=manifest['iso_sha256'], nested_assets=list(actual),
                 menu_strings=len(scopes['menu']), notices=notices['notices'],
                 unchanged_archive_rows=len(after)-len(actual), original_field_event_exact=True,
                 installed_knowledge_slots_verified=True, photographed_reward_route_verified=False,
                 layout_counts=manifest['dialogue_layout_guard']['counts'])
    UI.mkdir(parents=True, exist_ok=True)
    (UI / 'validation.en.json').write_text(json.dumps(proof, indent=2) + '\n', encoding='utf8')
    print(json.dumps(proof, indent=2))


if __name__ == '__main__':
    main()
