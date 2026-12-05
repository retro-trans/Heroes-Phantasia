"""Exercise the installed bubble fitter for the repaired dialogue styles."""
import argparse
import json
import sys
from pathlib import Path

import check_english_bubbles_v10_live as native
import dialogue_layout_guard as layout
from prepare_bubble_coverage_066 import RYUDOCK, SERISH, UI
from prepare_database_061 import read
from rebuild_dialogue import parse
from verify_bubble_coverage_066 import ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=45408)
    args = parser.parse_args()
    manifest_path = ROOT/'manifest.en.json'
    manifest = json.loads(manifest_path.read_bytes())
    proof = json.loads((UI/'preparation.en.json').read_bytes())
    exe = ROOT/'EBOOT.BIN'
    templates = layout.installed_templates(exe)
    widths = layout.widths_from(exe)
    resources = read(ROOT/'HP.CPK', proof['assets'])
    parsed = {name:parse(name,raw) for name,raw in resources.items()}
    cases = {}
    total = 0
    for record in proof['records']:
        name, index = record['resource'], record['reference_index']
        model = layout.inspect(name,resources[name],parsed[name],index,widths,templates)
        if model is None or model['status'] != 'fit':
            raise ValueError('Installed bubble does not pass the selected geometry model')
        shape = model['shape']
        for page_id, page in enumerate(model['pages']):
            raw = bytes.fromhex(page['body_hex'])+b'\0'
            lines = len(page['line_advances'])
            for point_id, point in enumerate(layout.posed_points(model['position_keys'])):
                for half in layout.parent_halves(model['pages']):
                    total += 1
                    expected = layout.ray_fit(shape,point,half,lines)
                    tag = f'{Path(name).stem}_{index}_p{page_id}_{point_id}_{half:.1f}'
                    group = (shape,lines,point[0]>=240,expected,half,b'\x01' in raw,b'\x0f' in raw)
                    if name in RYUDOCK and index == 57:
                        group = tag
                    if name in SERISH and index == 6:
                        group = tag = 'serish'
                    cases.setdefault(group,(tag,shape,*point,raw,lines,half,1.,0.,expected))
    native.load_templates = lambda: templates
    native.build = lambda: (exe.read_bytes(),manifest['setup_patch'])
    native.definitions = lambda: list(cases.values())
    native.ordered_scenes = lambda: ({},{'records':[]})
    destination = UI/'native_geometry.en.json'
    sys.argv = ['native','--port',str(args.port),'--manifest',str(manifest_path),'--run',
                '--output',str(destination)]
    native.main()
    result = json.loads(destination.read_bytes())
    result.update(full_modeled_cases=total,natural_scene_playback_verified=False)
    destination.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')


if __name__ == '__main__':
    main()
