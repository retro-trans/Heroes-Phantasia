"""Repair known speech-bubble overflows in the installed English corpus."""
import argparse
import copy
import json
import math
import struct
import sys
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch

import dialogue_layout_guard as layout
from append_cpk import main as append_archive
from bubble_metrics import TEMPLATE_BASE, TEMPLATE_STRIDE
from dialogue_tokens import tokenize_bytes, validate_controls
from executable_text_patch import Elf, encoded_text
from field_ui_patch import notation
from prepare_database_061 import read
from prepare_dialogue_guard_055 import wrap_page
from prepare_relocation_019 import section_load
from rebuild_dialogue import parse, rebuild

VERSION = '0.1.66'
BASE = Path('work/output/0.1.65-title-credit-vwf-4x-candidate')
OUT = Path('work/output/0.1.66-dialogue-assets')
UI = Path('work/ui/dialogue') / VERSION
QUEUE = Path('work/translation/en/bubble_coverage_066.json')
RYUDOCK = {'phase/bin/p103110.bin', 'phase/bin/p103111.bin'}
SERISH = {'phase/bin/p101010.bin', 'phase/bin/p101011.bin'}
COMBINED_NAME = {'phase/bin/p208060.bin', 'phase/bin/p208061.bin'}
BURSTS = {21: (141, 1.27), 51: (121, 1.18)}
RYUDOCK_TEXT = (
    "{1C}Ryudock{0E}We have a rough count{11}of the dimensional rifts{11}"
    "and know where they are.{12}{10}{01}1,{11}we crossed a rift to your{11}"
    "world just yesterday.{12}{0E}"
)
STAR = b'\x81\x99'
WIDE_SPACE = b'\x81\x40'


def text_at(parsed, index):
    return parsed['spans'][parsed['refs'][index][1]][0]


def visible_body(text):
    head, body = text.split(b'\x0e', 1)
    visible, end, suffix = body.partition(b'\x0e')
    return head + b'\x0e', visible, end + suffix


def clean_text(name, index, text):
    if name in RYUDOCK and index == 57:
        result = encoded_text(RYUDOCK_TEXT, 'ascii')
        validate_controls(notation(text), notation(result))
        return result, 'Ryudock estimates the number and whereabouts of the rifts and says the party crossed one to the protagonist’s world yesterday.'
    speaker, body, suffix = visible_body(text)
    if WIDE_SPACE in body:
        body = b'\x11'.join(line.replace(WIDE_SPACE, b' ').strip(b' ')
                            for line in body.split(b'\x11'))
    if STAR in body:
        body = body.replace(STAR, b'star')
    if name in COMBINED_NAME and index == 5:
        if body.count(b'\x010\x011') != 1:
            raise ValueError('Reviewed pair of name selectors differs')
        body = body.replace(b'\x010\x011', b'\x010 \x011')
        return speaker+body+suffix, 'Separates the two saved name components so they can wrap at a word boundary.'
    return speaker+body+suffix, 'Normalizes English spacing or spells out the spoken reference to a star.'


def standard(shape, templates):
    return shape >= 3 and (shape-3)%10 < 8 and templates[shape]['count'] == 10


def tip(shape, templates):
    return templates[shape]['outline'][(shape-3)%10+1]


def geometry_options(record, templates):
    shape = record['shape']
    positions = record['position_keys']
    yield shape, positions, None
    regular = standard(shape, templates)
    count = templates[shape]['count']
    if regular:
        old_tip = tip(shape, templates)
        ranked = []
        for other in range(len(templates)):
            if other == shape or not standard(other, templates):
                continue
            new_tip = tip(other, templates)
            dx, dy = (a-b for a, b in zip(old_tip, new_tip))
            revised = [(frame, x+dx, y+dy, angle, misc) if (x,y) != (0.,0.)
                       else (frame,x,y,angle,misc) for frame,x,y,angle,misc in positions]
            # Prefer the original side and direction, then the smallest
            # translation. In every alternative the authored tip is exact.
            rank = ((shape-3)%10 != (other-3)%10, old_tip[0]*new_tip[0] < 0,
                    math.hypot(dx, dy), other)
            ranked.append((rank, other, revised))
        for _, other, revised in sorted(ranked):
            yield other, revised, 'preserved_tail_tip'
        return
    # Tailless and burst shapes can use a wider native template of the same
    # kind. Keep their position wherever the resulting artwork fits.
    candidates = sorted(templates, key=lambda entry: entry['template_id'] in BURSTS)
    for candidate in candidates:
        if candidate['count'] != count or candidate['template_id'] == shape:
            continue
        outline = candidate['banks'][1]
        low_x, high_x = min(x for x,_ in outline), max(x for x,_ in outline)
        low_y, high_y = min(y for _,y in outline), max(y for _,y in outline)
        if high_x-low_x > 468 or high_y-low_y > 246:
            continue
        revised = [(frame, min(max(x, 6-low_x), 474-high_x),
                    min(max(y, 6-low_y), 252-high_y), angle, misc)
                   if (x,y) != (0.,0.) else (frame,x,y,angle,misc)
                   for frame,x,y,angle,misc in positions]
        yield candidate['template_id'], revised, 'same_native_bubble_style'


def packs(text, widths):
    speaker, body, suffix = visible_body(text)
    original = body.split(b'\x10')
    native = any(token.kind == 'control' and token.code == 1 for token in tokenize_bytes(body, True))
    spacing = [13 if c >= 32 else 0 for c in range(len(widths))] if native else widths
    measure = lambda tokens: sum(layout.token_advance(t, widths, native) for t in tokens)
    options = {text: (0, 0)}
    for cap in range(78, 431, 13 if native else 4):
        for lines in (4, 3, 2, 1):
            try:
                packed = [wrap_page(page+(suffix if n == len(original)-1 else b''),
                                    cap, lines, spacing, measure=measure)
                          for n, page in enumerate(original)]
            except ValueError:
                continue
            result = speaker+b'\x10'.join(page for pages, _, _ in packed for page in pages)
            extra = sum(steps for _, steps, _ in packed)
            options.setdefault(result, (extra, 1))
    result = []
    for new, (extra, changed) in options.items():
        if bytes(c for c in text if c not in (0x10,0x11,0x12,32)) != bytes(
                c for c in new if c not in (0x10,0x11,0x12,32)):
            raise ValueError('Reflow changed a word or control argument')
        pages = layout.measured_pages(visible_body(new)[1], widths)
        rows = [len(page['line_advances']) for page in pages]
        if sum(rows) <= 32 and max(rows) <= 7:
            result.append(((extra, changed, max(rows), sum(rows)), new, pages))
    return sorted(result, key=lambda entry: entry[0])


def fit_options(record, options, templates):
    # Store geometry decisions by row height and parent width, independent of
    # wording. A sentence with the same width can reuse the same native test.
    rays = {}
    for shape, positions, change in geometry_options(record, templates):
        mode = standard(shape, templates)
        points = layout.posed_points(positions)
        for _, text, pages in options:
            halves = layout.parent_halves(pages)
            native_fits = all(layout.fallback_fit(shape, pages, half, templates) for half in halves)
            if native_fits:
                return text, shape, positions, change, True
            if mode:
                rows = tuple(sorted({len(page['line_advances']) for page in pages}))
                key = (shape, points, halves, rows)
                if key not in rays:
                    rays[key] = all(layout.ray_fit(shape, point, half, height)
                                    for half in halves for height in rows for point in points)
                if rays[key]:
                    return text, shape, positions, change, False
    raise ValueError('No word-preserving arrangement fits the reviewed templates')


def apply_tracks(name, raw, parsed, result, changes):
    edits = {}
    owners = defaultdict(set)
    for index in range(len(parsed['refs'])):
        channel, row = layout.layer(name, raw, parsed, index)
        if row[5] != 3:
            continue
        for key in range(row[9]):
            owners[channel+row[10]+key*8+4].add(index)
        for key in range(row[13]):
            owners[channel+row[14]+key*20+4].add(index)
    for index, (shape, positions) in changes.items():
        channel, row = layout.layer(name, raw, parsed, index)
        old = struct.unpack_from('<H', raw, channel+row[10]+4)[0]
        for key in range(row[9]):
            at = channel+row[10]+key*8+4
            if old != struct.unpack_from('<H', raw, at)[0]:
                raise ValueError('Cannot rewrite a varying shape track')
            if old != shape:
                edits[at] = (index, struct.pack('<H', shape))
        for key, (_, x,y,_,_) in enumerate(positions):
            at = channel+row[14]+key*20+4
            data = struct.pack('<2f', x,y)
            if data != raw[at:at+8]:
                edits[at] = (index, data)
    changed = bytearray(result)
    for at, (index, value) in edits.items():
        if owners[at] != {index}:
            raise ValueError('Shape or position track is shared')
        changed[at:at+len(value)] = value
    return bytes(changed)


def prepare(selected, widths, templates):
    by_resource = defaultdict(list)
    for record in selected:
        by_resource[record['resource']].append(record)
    parsed_assets = read(BASE/'HP.CPK', by_resource)
    assets, records, queue, blocked = {}, [], [], []
    for name, raw in parsed_assets.items():
        parsed = parse(name, raw)
        replacements, changes = {}, {}
        for rec in by_resource[name]:
            index = rec['reference_index']
            text = text_at(parsed, index)
            off = parsed['refs'][index][1]
            siblings = [n for n, (_, address) in enumerate(parsed['refs']) if address==off]
            if len(siblings) != 1:
                blocked.append((name,index,'Shared text owner needs review'))
                continue
            clean, note = clean_text(name,index,text)
            if name in SERISH and index == 6:
                expected = [(409.,49.), (409.,49.), (369.,99.)]
                if [tuple(key[1:3]) for key in rec['position_keys']] != expected:
                    raise ValueError('Reviewed Serish track differs')
                channel, row = layout.layer(name,raw,parsed,index)
                if (row[15],row[17]) != (1,1) or any(struct.unpack_from('<4f',raw,channel+offset) != value
                        for offset, value in ((row[16],(0.,0.,0.,0.)), (row[18],(0.,1.,1.,1.)))):
                    raise ValueError('Serish transform is not stationary with unit scale')
                new, shape = clean, rec['shape']
                keys = [(time,369.,99.,z,misc) for time,_,_,z,misc in rec['position_keys']]
                change, native = 'reviewed_serish_lip_pose', False
            else:
                try:
                    new, shape, keys, change, native = fit_options(rec,packs(clean,widths),templates)
                except ValueError as ex:
                    blocked.append((name,index,str(ex)))
                    continue
            if new != text:
                replacements[index] = new
                queue.append(dict(id=f'bubble_066_{Path(name).stem}_{index}', file=name, source=notation(text),
                                  target=notation(new), status='translated', category='speech_bubble_layout',
                                  notes=note if clean!=text else 'Preserves wording and runtime substitutions through reflow.'))
            if change:
                changes[index] = (shape, keys)
            records.append(dict(resource=name, reference_index=index, original_shape=rec['shape'],
                shape=shape, geometry=change, original_fallback_fits=native,
                previous_parent_width=rec.get('parent_maximum_width'),
                new_width=max(v for page in layout.measured_pages(visible_body(new)[1],widths)
                              for v in page['line_advances'])))
        if replacements or changes:
            rebuilt, new_parsed = rebuild(name,raw,replacements)
            assets[name] = apply_tracks(name,raw,parsed,rebuilt,changes)
            for rec in by_resource[name]:
                index = rec['reference_index']
                if index in replacements or index in changes:
                    after = layout.inspect(name,assets[name],new_parsed,index,widths,templates)
                    if after is None or after['status'] != 'fit':
                        raise ValueError('Prepared layout fails guard: '+repr(after))
    return assets, records, queue, blocked


def widened_executable(raw, archive):
    checked = 0
    for name, resource in layout.resources(archive):
        parsed = parse(name, resource)
        for index in range(len(parsed['refs'])):
            channel, row = layout.layer(name,resource,parsed,index)
            if row[5] == 3 and any(struct.unpack_from('<H',resource,channel+row[10]+key*8+4)[0] in BURSTS
                    for key in range(row[9])):
                raise ValueError('A reserved shout template has an existing owner')
            checked += 1
    elf = Elf(raw)
    result = bytearray(raw)
    spans = []
    for slot, (source, scale) in BURSTS.items():
        source_at = elf.file_offset(TEMPLATE_BASE+source*TEMPLATE_STRIDE,TEMPLATE_STRIDE)
        block = bytearray(raw[source_at:source_at+TEMPLATE_STRIDE])
        count = struct.unpack_from('<H',block)[0]
        rva = TEMPLATE_BASE+slot*TEMPLATE_STRIDE
        start = elf.file_offset(rva,TEMPLATE_STRIDE)
        if count != 17 or struct.unpack_from('<H',raw,start)[0] != count:
            raise ValueError('Reserved shout template format differs')
        for bank in (0x0c,0xfc):
            for key in range(count):
                offset = bank+key*8
                x = struct.unpack_from('<f',block,offset)[0]
                struct.pack_into('<f',block,offset,x*scale)
        for offset in (4,8):
            struct.pack_into('<h',block,offset,round(struct.unpack_from('<h',block,offset)[0]*scale))
        result[start:start+TEMPLATE_STRIDE] = block
        spans.append((rva,rva+TEMPLATE_STRIDE))
    changed = bytes(result)
    if Elf(changed).ph != elf.ph or Elf(changed).relocs != elf.relocs:
        raise ValueError('Shout templates changed loaded extents or relocations')
    for base in (0x08804000,0x08900000,0x08fff000):
        before, _, _, _ = section_load(raw,base)
        after, _, skipped, _ = section_load(changed,base)
        if skipped or before[1:] != after[1:] or any(
                a != b and not any(lo <= i < hi for lo,hi in spans)
                for i,(a,b) in enumerate(zip(before[0],after[0]))):
            raise ValueError('Unrelated loaded memory changed')
    return changed, checked


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    exe = BASE/'EBOOT.BIN'
    archive = BASE/'HP.CPK'
    manifest = json.loads((BASE/'manifest.en.json').read_bytes())
    incoming = exe.read_bytes()
    if layout.sha(incoming) != manifest['output_elf_sha256']:
        raise ValueError('Base executable differs from its manifest')
    before = layout.audit(archive,exe)
    selected = [r for r in before['records'] if r['status'] != 'fit']
    changed_exe, shape_references = widened_executable(incoming,archive)
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as temp:
        path = Path(temp)/'EBOOT.BIN'
        path.write_bytes(changed_exe)
        templates = layout.installed_templates(path)
        contract = layout.runtime_contract(path)
    assets, records, queue, blocked = prepare(selected,layout.widths_from(exe),templates)
    summary = dict(version=VERSION, before=before['counts'], changed_resources=len(assets),
                   repaired_owners=len(records), existing_shape_references_checked=shape_references, blocked=blocked)
    print(json.dumps(summary, indent=2), flush=True)
    if not args.write:
        return
    if blocked or OUT.exists():
        raise ValueError('Unresolved layout or preparation output already exists')
    OUT.mkdir(parents=True)
    UI.mkdir(parents=True, exist_ok=True)
    def dump(path, data):
        path.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    old = json.loads(Path('work/ui/menu/0.1.65/layout_exceptions.en.json').read_bytes())
    exceptions = {**old, 'version':VERSION, 'runtime_contract':contract,
                  'retained_maximum_name_risks':[], 'records':[]}
    dump(UI/'layout_exceptions.en.json',exceptions)
    dump(UI/'preparation.en.json',summary | {'records':records,
         'assets':{name:layout.sha(value) for name,value in assets.items()}})
    dump(QUEUE,dict(schema_version=1,language='en',rows=queue))
    report = copy.deepcopy(manifest['setup_patch'])
    digest = layout.sha(changed_exe)
    report.update(version=VERSION, input_version='0.1.65', input_sha256=manifest['output_elf_sha256'],
                  output_elf_sha256=digest, output_sha256=digest, elf_bytes=len(changed_exe),
                  runtime_verified=False)
    (OUT/'EBOOT.BIN').write_bytes(changed_exe)
    dump(OUT/'executable.en.json',report)
    argv = ['append_cpk','--archive',str(archive),'--expected-sha256',manifest['dialogue_cpk_sha256'],
            '--version',VERSION,'--output',str(OUT/'HP.CPK'),'--write']
    for name, value in assets.items():
        path = OUT/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(value)
        argv.extend(('--replace',name+'='+str(path)))
    with patch.object(sys,'argv',argv):
        append_archive()


if __name__ == '__main__':
    main()
