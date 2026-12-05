"""Verify the complete installed bubble audit and selected ISO resources."""
import json
import math
from pathlib import Path

import dialogue_layout_guard as layout
from inspect_iso import inventory
from prepare_bubble_coverage_066 import RYUDOCK, SERISH, UI, VERSION, text_at, tip
from prepare_database_061 import read
from rebuild_dialogue import parse
from title_stamp import RESOURCE, prepare
from verify_database_061 import toc

ROOT = Path('work/output') / (VERSION + '-title-credit-vwf-4x-candidate')


def main():
    manifest = json.loads((ROOT/'manifest.en.json').read_bytes())
    prep = json.loads((UI/'preparation.en.json').read_bytes())
    base = Path(manifest['base_manifest']).parent
    archive = ROOT/'HP.CPK'
    exe = ROOT/'EBOOT.BIN'
    exe_data = exe.read_bytes()
    guard = manifest['dialogue_layout_guard']
    if (manifest['version'] != VERSION or not guard['guard_passed']
            or guard['counts']['overflow'] or guard['counts']['unverified']):
        raise ValueError('The installed dialogue audit contains unresolved owners')
    exceptions = Path(manifest['dialogue_layout_exception_path'])
    if layout.sha(exceptions.read_bytes()) != guard['exception_fingerprints_sha256']:
        raise ValueError('Layout baseline differs')
    if layout.sha(exe_data) != manifest['output_elf_sha256']:
        raise ValueError('Executable digest differs')
    actual = read(archive, {*prep['assets'], RESOURCE})
    for name, digest in prep['assets'].items():
        if layout.sha(actual[name]) != digest:
            raise ValueError('Dialogue resource differs: '+name)
    if actual[RESOURCE] != prepare(manifest['config'])[0]:
        raise ValueError('Title stamp differs')
    before_toc, after_toc = toc(base/'HP.CPK'), toc(archive)
    if (len(before_toc) != len(after_toc)
            or {a[0] for a,b in zip(before_toc,after_toc) if a!=b} != set(actual)):
        raise ValueError('Unselected archive entries changed')
    templates = layout.installed_templates(exe)
    widths = layout.widths_from(exe)
    selected = read(base/'HP.CPK', prep['assets'])
    for row in prep['records']:
        name, index = row['resource'], row['reference_index']
        old_raw, new_raw = selected[name], actual[name]
        old_parsed, new_parsed = parse(name,old_raw), parse(name,new_raw)
        current = layout.inspect(name,new_raw,new_parsed,index,widths,templates)
        if current['status'] != 'fit' or current['parent_maximum_width'] != row['new_width']:
            raise ValueError('Installed owner differs: '+repr(row))
        if row['geometry'] == 'preserved_tail_tip':
            old = layout.inspect(name,old_raw,old_parsed,index,widths,templates)
            old_dx, old_dy = tip(old['shape'],templates)
            new_dx, new_dy = tip(current['shape'],templates)
            for previous, repaired in zip(old['position_keys'],current['position_keys'],strict=True):
                if previous[0] != repaired[0] or previous[3:] != repaired[3:]:
                    raise ValueError('Tail key timing or transform differs')
                if previous[1:3] != (0.,0.) and not (
                        math.isclose(previous[1]+old_dx, repaired[1]+new_dx, abs_tol=1e-4)
                        and math.isclose(previous[2]+old_dy, repaired[2]+new_dy, abs_tol=1e-4)):
                    raise ValueError('Authored speaker tip moved')
        if name in RYUDOCK and index==57:
            text = text_at(new_parsed,index)
            prose = text.replace(b'\x11', b' ').replace(b'\x12\x10', b' ')
            if not (b'\x011,' in text and b'world just yesterday.' in prose and current['parent_maximum_width'] < 480):
                raise ValueError('Reported line no longer retains its complete meaning or name')
        if name in SERISH and index==6 and current['position']!=[369.,99.]:
            raise ValueError('Reviewed Serish placement changed')
    image = Path(manifest['iso_path'])
    files = {entry['path']:entry for entry in inventory(image)}
    with image.open('rb') as stream:
        entry = files['PSP_GAME/SYSDIR/EBOOT.BIN']
        stream.seek(entry['offset'])
        if stream.read(entry['size']) != exe_data:
            raise ValueError('Nested executable differs')
        cpk_start = files['PSP_GAME/USRDIR/HP.CPK']['offset']
        for name, entry, offset in after_toc:
            if name in actual:
                stream.seek(cpk_start+offset)
                if stream.read(entry['FileSize']) != actual[name]:
                    raise ValueError('Nested dialogue or title differs: '+name)
    proof = dict(version=VERSION,iso_sha256=manifest['iso_sha256'],layout_counts=guard['counts'],
                 repaired_owners=len(prep['records']),chapter_archives=len(prep['assets']),
                 unchanged_archive_entries=len(after_toc)-len(actual),nested_readback_passed=True)
    (UI/'validation.en.json').write_text(json.dumps(proof,indent=2)+'\n',encoding='utf8')
    print(json.dumps(proof,indent=2))


if __name__ == '__main__':
    main()
