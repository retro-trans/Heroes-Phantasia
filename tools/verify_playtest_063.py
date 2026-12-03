"""Check the screenshot fixes in the final CPK and inside the bootable ISO."""
import json
from pathlib import Path

from inspect_iso import inventory
from notice_allocation_guard import enforce
from prepare_database_061 import read
from prepare_playtest_063 import BASE, EVENT, HQ, OUT, TUTORIAL, VERSION
from title_stamp import RESOURCE, prepare
from verify_database_061 import toc

ROOT = Path('work/output') / (VERSION + '-title-credit-vwf-4x-candidate')
UI = Path('work/ui/dialogue') / VERSION


def main():
    manifest = json.loads((ROOT / 'manifest.en.json').read_bytes())
    executable = (ROOT / 'EBOOT.BIN').read_bytes()
    if executable != (OUT / 'EBOOT.BIN').read_bytes():
        raise ValueError('Installed executable differs')
    audit = enforce(executable, manifest['setup_patch'])
    if audit != manifest['notice_allocation_guard'] or audit['notices'] != 16:
        raise ValueError('Installed row allocation audit differs')
    archive = ROOT / 'HP.CPK'
    names = [*HQ, TUTORIAL, RESOURCE]
    selected = read(archive, [*names, EVENT])
    if selected.pop(EVENT) != read(BASE / 'HP.CPK', [EVENT])[EVENT]:
        raise ValueError('Episode 2 event changed')
    title, *_ = prepare(manifest['config'])
    if selected[RESOURCE] != title or manifest['config']['version'] != VERSION:
        raise ValueError('Installed title stamp differs')
    for name in (*HQ, TUTORIAL):
        if selected[name] != (OUT / name).read_bytes():
            raise ValueError('Installed text asset differs: ' + name)
    before, after = toc(BASE / 'HP.CPK'), toc(archive)
    if len(before) != len(after) or {a[0] for a, b in zip(before, after) if a != b} != set(names):
        raise ValueError('Archive rows beyond the reviewed changes differ')
    iso = Path(manifest['iso_path'])
    entries = {entry['path']: entry for entry in inventory(iso)}
    with iso.open('rb') as stream:
        stream.seek(entries['PSP_GAME/SYSDIR/EBOOT.BIN']['offset'])
        if stream.read(len(executable)) != executable:
            raise ValueError('Nested executable differs')
        cpk_start = entries['PSP_GAME/USRDIR/HP.CPK']['offset']
        for name, metadata, offset in after:
            if name in selected:
                stream.seek(cpk_start + offset)
                if stream.read(metadata['FileSize']) != selected[name]:
                    raise ValueError('Nested resource differs: ' + name)
    if iso.stat().st_size != manifest['iso_bytes'] or not manifest['dialogue_layout_guard']['guard_passed']:
        raise ValueError('Final ISO size or corpus layout audit differs')
    proof = dict(version=VERSION, iso_sha256=manifest['iso_sha256'], notice_count=audit['notices'],
                 unchanged_archive_rows=len(after)-len(names), nested_assets_verified=names,
                 episode_event_exact=True, layout_counts=manifest['dialogue_layout_guard']['counts'])
    UI.mkdir(parents=True, exist_ok=True)
    (UI / 'validation.en.json').write_text(json.dumps(proof, indent=2) + '\n', encoding='utf8')
    print(json.dumps(proof, indent=2))


if __name__ == '__main__':
    main()
