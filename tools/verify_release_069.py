"""Verify the v0.1.69 catalog routes and release assets."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

from package_release import sha
from package_release_069 import OUT, UPSTREAM, TARGET_SHA, VERSION

REPO = 'retro-trans/Heroes-Phantasia'
TAG = 'v' + VERSION
DOC = Path('docs/releases') / VERSION


def api(path):
    return json.loads(subprocess.check_output(['gh', 'api', path], encoding='utf8'))


def manifest():
    return json.loads((OUT / 'BUILD-MANIFEST.json').read_bytes())


def routes(catalog_path):
    sys.path.insert(0, str(UPSTREAM.resolve()))
    from retro_trans.catalog import Catalog, matches

    release = manifest()
    catalog = catalog_path or UPSTREAM / 'retro_trans/resources/catalog.json'
    data = json.loads(catalog.read_bytes())
    if catalog_path:
        row = next(r for r in data['releases'] if r['repo'] == REPO and r['tag'] == TAG)
        if row['manifest'] != release:
            raise ValueError('Published catalog manifest differs')
    else:
        assets = {r['patch']: f'https://github.com/{REPO}/releases/download/{TAG}/{r["patch"]}'
                  for r in release['patches']}
        data['releases'].append(dict(repo=REPO, tag=TAG, manifest=release, assets=assets))
    graph = Catalog(data)
    game = ('heroes-phantasia', 'English', 'en')
    target = graph.nodes[(*game, VERSION)]
    checked = {}
    for row in release['patches']:
        v = row['source_version']
        source = graph.nodes[(*game, v)]
        if not matches(source, {'sha256': row['source_sha256']}, row['source_bytes']):
            raise ValueError('Patch source is not recognized')
        plan = graph.plan(source, 'Latest')
        if plan.target.id != target.id or len(plan.edges) != 1:
            raise ValueError('Expected a direct route from ' + v)
        asset = plan.edges[0].asset
        if (asset.name, asset.size, asset.sha256) != (row['patch'], row['patch_bytes'], row['patch_sha256']):
            raise ValueError('Catalog patch differs from the manifest')
        if graph.plan(source, VERSION).target.id != target.id:
            raise ValueError('Explicit version route differs')
        checked[v] = [asset.name]
    for version, steps in [('0.1.62', 2), ('0.1.61', 3), ('0.1.50', 4), ('0.1.45', 5)]:
        plan = graph.plan(graph.nodes[(*game, version)], 'Latest')
        if plan.target.id != target.id or len(plan.edges) != steps:
            raise ValueError('Published upgrade chain changed for ' + version)
        checked[version] = [edge.asset.name for edge in plan.edges]
    if (not matches(target, {'sha256': TARGET_SHA}, release['patches'][0]['target_bytes'])
            or graph.plan(target, 'Latest').edges):
        raise ValueError('Current version should require no patch')
    if any(matches(node, {'sha256': '0'*64}, 1415020544) for node in graph.nodes.values()):
        raise ValueError('Unknown image accepted')
    return dict(version=VERSION, source_commit=release['source_commit'], catalog_sha256=sha(catalog),
                public=bool(catalog_path), routes=checked, current_version_no_op=True, unknown_hash_rejected=True)


def publication(public):
    release = next(r for r in api(f'repos/{REPO}/releases?per_page=100') if r['tag_name'] == TAG)
    if release['prerelease'] or release['draft'] == public or release['author']['login'] != 'binhlt0402':
        raise ValueError('Unexpected GitHub release state or author')
    installed = {row['name']: row for row in release['assets']}
    expected = {file.name: file for file in OUT.iterdir() if file.is_file()}
    if installed.keys() != expected.keys() or len(expected) != 5:
        raise ValueError('Uploaded asset list differs')
    checked = []
    for name, file in expected.items():
        row = installed[name]
        digest = sha(file)
        if row['state'] != 'uploaded' or row['size'] != file.stat().st_size or row['digest'] != 'sha256:' + digest:
            raise ValueError('Uploaded bytes differ: ' + name)
        checked.append(dict(name=name, bytes=row['size'], sha256=digest))
    commit = manifest()['source_commit']
    if api(f'repos/{REPO}/commits/{commit}')['sha'] != commit:
        raise ValueError('Manifest source commit is missing')
    if public:
        ref = api(f'repos/{REPO}/git/ref/tags/{TAG}')['object']
        if ref['type'] != 'commit' or ref['sha'] != commit:
            raise ValueError('Published tag points to a different commit')
    return dict(version=VERSION, url=release['html_url'], source_commit=commit, public=public, assets=checked)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog', type=Path)
    parser.add_argument('--publication', choices=('draft', 'public'))
    args = parser.parse_args()
    proof = publication(args.publication == 'public') if args.publication else routes(args.catalog)
    name = args.publication + '-assets' if args.publication else ('public-routes' if args.catalog else 'candidate-routes')
    with (DOC / (name + '.en.json')).open('x', encoding='utf8') as stream:
        json.dump(proof, stream, indent=2)
        stream.write('\n')
    print(json.dumps(proof, indent=2))


if __name__ == '__main__':
    main()
