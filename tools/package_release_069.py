"""Package the reviewed 0.1.69 image with Retro Trans Tools."""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from package_release import ORIGINAL_SHA

VERSION = '0.1.69'
PIN = 'f6c006962fd7472fe39b24e3b5364471724335df'
UPSTREAM = Path('work/source/release_069/retro-trans-tools')
CACHE = Path('work/source/release_045/engine-cache')
BASE = Path('work/output/0.1.69-title-credit-vwf-4x-candidate')
OUT = Path('work/output/0.1.69-release')
TARGET_SHA = '870f0919d92ece4224d1e6bfda7ab4b844ab7024054e6a284385dbe0cb3c861a'
PREVIOUS_SHA = 'e21779587e2af8dae1419733567a43a141051c52b93c263749ec9c988ea51d25'
TARGET_BYTES = 2905112576
PREVIOUS_BYTES = 2873188352


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-commit', required=True)
    parser.add_argument('--staging', type=Path, required=True,
                        help='Temporary directory for reconstructing the published 0.1.64 ISO')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    commit = subprocess.check_output(['git', 'rev-parse', args.source_commit + '^{commit}'], text=True).strip()
    if commit != args.source_commit or len(commit) != 40:
        raise ValueError('Supply the exact translation source commit')
    git = ['git', '-C', str(UPSTREAM)]
    if (subprocess.check_output(git + ['rev-parse', 'HEAD'], text=True).strip() != PIN
            or subprocess.check_output(git + ['status', '--porcelain'], text=True).strip()):
        raise ValueError('Retro Trans Tools checkout differs from the pinned source')
    manifest = json.loads((BASE / 'manifest.en.json').read_bytes())
    proof = json.loads(Path('docs/releases/0.1.69/installed_readback.en.json').read_bytes())
    if (manifest['version'] != VERSION or manifest['iso_sha256'] != TARGET_SHA
            or proof['iso_sha256'] != TARGET_SHA or manifest['iso_bytes'] != TARGET_BYTES):
        raise ValueError('Reviewed build identity differs')
    stage = args.staging.resolve(strict=True)
    original = Path('Heroes Phantasia (Japan).iso').resolve(strict=True)
    previous = stage / '0.1.64.iso'
    target = (BASE / f'Heroes-Phantasia-{VERSION}-title-credit-vwf-4x-candidate.iso').resolve(strict=True)
    published = Path('work/output/0.1.64-release')
    published_manifest = json.loads((published / 'BUILD-MANIFEST.json').read_bytes())
    full, = [row for row in published_manifest['patches'] if row['source_version'] == 'original']
    if (full['source_sha256'] != ORIGINAL_SHA or full['target_sha256'] != PREVIOUS_SHA
            or full['target_bytes'] != PREVIOUS_BYTES):
        raise ValueError('Published v0.1.64 recovery route differs')
    patches = [
        dict(patch=name, edition='English', language='en', source_version=version,
             source_format='iso', target_format='iso', source=str(source), target=str(target))
        for name, version, source in (
            ('Heroes-Phantasia-English-0.1.69.xdelta', 'original', original),
            ('Heroes-Phantasia-English-0.1.64-to-0.1.69.xdelta', '0.1.64', previous),
        )
    ]
    print(json.dumps(dict(version=VERSION, source_commit=commit, packager_commit=PIN,
                          target_sha256=TARGET_SHA, patches=[row['patch'] for row in patches],
                          restore_previous=not previous.exists()), indent=2), flush=True)
    if not args.write:
        return
    if OUT.exists():
        raise FileExistsError(OUT)
    sys.path.insert(0, str(UPSTREAM.resolve()))
    from retro_trans.core import decode, engine_context, sha256_file
    from retro_trans.release import build_release, validate_directory

    if sha256_file(original) != ORIGINAL_SHA or sha256_file(target) != TARGET_SHA:
        raise ValueError('Staged inputs differ')
    if not previous.exists():
        delta = published / full['patch']
        if sha256_file(delta) != full['patch_sha256']:
            raise ValueError('Archived full patch differs')
        print('Reconstructing published v0.1.64 for the upgrade.', flush=True)
        with engine_context(cache=CACHE) as engine:
            decode(engine, original, delta, previous, PREVIOUS_BYTES)
    if previous.stat().st_size != PREVIOUS_BYTES or sha256_file(previous) != PREVIOUS_SHA:
        raise ValueError('Restored v0.1.64 does not match the published ISO')
    config = dict(game_id='heroes-phantasia', game_name='Heroes Phantasia', platform='PSP', version=VERSION,
                  source_commit=commit, patches=patches,
                  package_ids=[dict(platform='PSP', kind='project', id='heroes-phantasia')])
    config_path = stage / 'release-local.json'
    config_path.write_text(json.dumps(config, indent=2) + '\n', encoding='utf8')
    last = None

    def progress(message, fraction=None):
        nonlocal last
        if message != last:
            print(message, flush=True)
            last = message

    package = stage / 'package'
    result = build_release(config_path, package, progress=progress, cache=CACHE)
    if [row['source_sha256'] for row in result['patches']] != [ORIGINAL_SHA, PREVIOUS_SHA]:
        raise ValueError('Release source identities differ')
    if any(row['target_sha256'] != TARGET_SHA for row in result['patches']):
        raise ValueError('Release target identity differs')
    shutil.copytree(package, OUT)
    validate_directory(OUT)
    print('Both patches reproduce the exact v0.1.69 ISO.', flush=True)


if __name__ == '__main__':
    main()
