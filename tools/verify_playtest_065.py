"""Verify the local image's installed text, geometry, atlas cells and version."""
import json
import struct
from pathlib import Path

import dialogue_layout_guard as layout
from executable_text_patch import Elf, encoded_text
from inspect_iso import inventory
from native_menu_install_plan import cstring
from prepare_database_061 import read
from prepare_playtest_065 import ASSETS, BASE, FIELD, FIELD_SHAPE, FIELD_LINE, HIDEO_LINE
from prepare_playtest_065 import OUT, SERISH, SPIRIT, SPIRIT_COLOR, UI, VERSION, VIEW_SLOT, VIEW_TEXT
from rebuild_dialogue import parse
from title_stamp import RESOURCE, prepare
from verify_database_061 import toc

ROOT = Path('work/output') / (VERSION + '-title-credit-vwf-4x-candidate')


def main():
    manifest = json.loads((ROOT / 'manifest.en.json').read_bytes())
    executable = ROOT / 'EBOOT.BIN'
    elf = Elf(executable.read_bytes())
    if (manifest['version'] != VERSION or elf.data != (OUT / 'EBOOT.BIN').read_bytes()
            or manifest['output_elf_sha256'] != layout.sha(elf.data)):
        raise ValueError('Installed executable or version differs')
    if elf.word(VIEW_SLOT) != VIEW_TEXT or cstring(elf, VIEW_TEXT) != b'View\0':
        raise ValueError('Equip display slot differs')
    archive = ROOT / 'HP.CPK'
    selected = {*ASSETS, FIELD, *SERISH, SPIRIT}
    actual = read(archive, selected | {RESOURCE})
    proof = manifest['setup_patch']['playtest_065']
    if any(layout.sha(actual[name]) != proof[name]['sha256'] for name in selected):
        raise ValueError('Installed archive resource differs')
    before, after = toc(BASE / 'HP.CPK'), toc(archive)
    if len(before) != len(after) or {a[0] for a, b in zip(before, after) if a != b} != selected | {RESOURCE}:
        raise ValueError('Unexpected archive inventory changes')
    templates = layout.installed_templates(executable)
    widths = layout.widths_from(executable)
    for name, index, target in [(FIELD, 1, FIELD_LINE), *((name, 17, HIDEO_LINE) for name in SERISH)]:
        parsed = parse(name, actual[name])
        if parsed['spans'][parsed['refs'][index][1]][0] != encoded_text(target, 'ascii'):
            raise ValueError('Installed dialogue row differs: ' + name)
        model = layout.inspect(name, actual[name], parsed, index, widths, templates)
        if model['status'] != 'fit' or name == FIELD and (
                model['shape'] != FIELD_SHAPE or not model['fallback_white_interior_fit']):
            raise ValueError('Installed layout does not fit: ' + name)
    spirit = actual[SPIRIT]
    start = struct.unpack_from('<I', spirit, 8)[0]
    current, next_row = struct.unpack_from('<2I', spirit, start + 30*4)
    text = spirit[start+1024+current:start+1024+next_row].rstrip(b'\0')
    if (text.count(SPIRIT_COLOR) != 5 or b'Lasts 5 turns.\x0e' not in text):
        raise ValueError('Installed Spirit effect or color commands differ')
    title, *_ = prepare(manifest['config'])
    if title != actual[RESOURCE]:
        raise ValueError('Title bytes differ')
    image = Path(manifest['iso_path'])
    files = {row['path']: row for row in inventory(image)}
    with image.open('rb') as stream:
        entry = files['PSP_GAME/SYSDIR/EBOOT.BIN']
        stream.seek(entry['offset'])
        if stream.read(entry['size']) != elf.data:
            raise ValueError('Nested executable differs')
        cpk_start = files['PSP_GAME/USRDIR/HP.CPK']['offset']
        for name, entry, offset in after:
            if name in actual:
                stream.seek(cpk_start+offset)
                if stream.read(entry['FileSize']) != actual[name]:
                    raise ValueError('Nested resource differs: ' + name)
    guard = manifest['dialogue_layout_guard']
    if not guard['guard_passed'] or image.stat().st_size != manifest['iso_bytes']:
        raise ValueError('Image length or layout guard differs')
    result = dict(version=VERSION, iso_sha256=manifest['iso_sha256'], archive_resources=sorted(actual),
                  unchanged_archive_entries=len(after)-len(actual),
                  installed_dialogue_cases=3, spirit_palette_rows=proof[SPIRIT]['colored_records'],
                  layout_counts=guard['counts'], nested_readback_passed=True)
    (UI / 'validation.en.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
