"""Repair the reported menu, results, and Episode 2 text."""
import argparse
import copy
import json
import struct
import sys
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageFont

import dialogue_layout_guard as layout
from append_cpk import main as append_archive
from dialogue_tokens import validate_controls
from executable_text_patch import Elf, encoded_text, reference_index, ORIGINAL
from field_ui_patch import notation
from inspect_font_assets import texture, unswizzle
from native_menu_install_plan import cstring
from notice_allocation_guard import enforce
from prepare_battle_labels_045 import FONT
from prepare_database_061 import read
from prepare_menu_labels_052 import ASSETS
from prepare_playtest_063 import EVENT, SOURCE
from prepare_relocation_019 import coverage, section_load, sections
from rebuild_dialogue import parse, rebuild
from title_stamp import swizzle

VERSION = '0.1.64'
BASE = Path('work/output/0.1.63-title-credit-vwf-4x-candidate')
OUT = Path('work/output/0.1.64-playtest-assets')
UI = Path('work/ui/menu') / VERSION
QUEUE = Path('work/translation/en/playtest_064.json')
EXE_SHA = '90e701d6902436a5078193ae4a9af3a74c87722e9bfcdd3429638d6fae9d4b5a'
CPK_SHA = '895054de23eeb5d1c9b2073baf56c09496a07af1dc0f931f81d52c65c1036d35'
SERISH = ('phase/bin/p102070.bin', 'phase/bin/p102071.bin')
SERISH_TARGET = (
    "{1C}Princess Serish{0E}Yes. I'm Serish, rightful heir{11}"
    'to the Soon royal family.{12}{0E}'
)
TAB_CELLS = ((56, 32, 'Normal'), (88, 32, 'Special'), (120, 48, 'Accessory'))
MENU_SLOTS = {
    (0x94760, 21): 'Review Team',
    (0x94760, 123): 'Auto Chain On',
    (0x94760, 124): 'Auto Chain Off',
    (0x94760, 128): 'Alert',
    (0x94760, 129): 'On',
    (0x94760, 130): 'Off',
    (0x94760, 151): 'Apply to All',
    (0x94760, 161): 'Edit',
    (0x94760, 167): 'By Series',
    (0x94760, 182): 'Atk Order',
    (0x94760, 193): 'Set All',
    (0x94760, 213): 'Swap Sides',
    (0x94760, 214): 'Swap Rows',
    (0x94760, 215): 'Swap Member',
    (0x94760, 223): 'Units',
    (0x94760, 226): 'Change Member',
    (0x95450, 17): 'Set automatic{0E}',
    (0x95450, 18): 'Chain Actions.{0E}',
    (0x95450, 63): '{1A}1{17}2[Apply to All]{11}{11}{17}2{16}08Caution{16}04{11}'
                    '{17}2{16}08Applies to every character.{16}04{0E}',
    (0x962e0, 78): 'Merc Might',
}


def queue_row(name, index, source, target, category, notes):
    return dict(id=f'playtest_064_{Path(name).stem}_{index}', file=name,
                source=notation(source), target=target, category=category,
                status='translated', notes=notes)


def tabs(name, raw, native):
    offset = ASSETS[name][0]
    tex = texture(raw, offset)
    source = texture(native, offset)
    width, height = tex['width'], tex['height']
    if (width, height) != (256, 336) or tex['palette'] != source['palette']:
        raise ValueError('Resident atlas format or palette differs')
    pixels = bytearray(unswizzle(tex['pixels'], width, height))
    original = unswizzle(source['pixels'], width, height)
    palette = [tuple(tex['palette'][n:n+4]) for n in range(0, 1024, 4)]
    previews, evidence = [], []
    for x, cell_width, label in TAB_CELLS:
        y, cell_height = 144, 16
        allowed = sorted({original[(y+dy)*width+x+dx]
                          for dy in range(cell_height) for dx in range(cell_width)})
        if any(palette[index][:3] != (255, 255, 255) for index in allowed):
            raise ValueError('Original tab is not a white alpha mask')
        # Preserve the original render contract. The game tints these masks
        # to dark ink on the selected tab and uses white on the inactive tab.
        for size in range(14, 7, -1):
            font = ImageFont.truetype(str(FONT), size * 4)
            left, top, right, bottom = font.getbbox(label)
            if right-left <= (cell_width-4)*4 and bottom-top <= (cell_height-4)*4:
                break
        else:
            raise ValueError('Tab label does not fit')
        glyph = Image.new('L', (cell_width*4, cell_height*4))
        ink_x = (glyph.width-right+left)//2
        ink_y = (glyph.height-bottom+top)//2
        ImageDraw.Draw(glyph).text((ink_x-left, ink_y-top), label, font=font, fill=255)
        mapping = [min(allowed, key=lambda index: abs(palette[index][3]-alpha)) for alpha in range(256)]
        mask = glyph.resize((cell_width, cell_height), Image.Resampling.LANCZOS)
        alpha = bytearray()
        for iy in range(cell_height):
            for ix in range(cell_width):
                index = mapping[mask.getpixel((ix, iy))]
                pixels[(y+iy)*width+x+ix] = index
                alpha.append(palette[index][3])
        alpha_mask = Image.frombytes('L', mask.size, bytes(alpha))
        if not alpha_mask.getbbox() or max(alpha) != 255 or min(alpha) != 0:
            raise ValueError('The tab no longer contains ink and background')
        for ink, background in ((0, 240), (255, 96)):
            previews.append(Image.composite(Image.new('L', mask.size, ink),
                                             Image.new('L', mask.size, background), alpha_mask))
        evidence.append(dict(label=label, rectangle=[x,y,cell_width,cell_height], font_px=size,
                             white_alpha_palette=True, ink_bounds=list(alpha_mask.getbbox())))
    at = tex['pixel_offset']
    changed = raw[:at] + swizzle(pixels, width, height) + raw[at+len(pixels):]
    if unswizzle(texture(changed, offset)['pixels'], width, height) != pixels:
        raise ValueError('Resident atlas pixel readback differs')
    sheet = Image.new('L', (96, 50))
    for index, image in enumerate(previews):
        sheet.paste(image, (48*(index%2), 17*(index//2)))
    return changed, evidence, sheet.resize((576, 300), Image.Resampling.NEAREST)


def serish(name, asset, original, widths):
    before = parse(name, asset)
    native = parse(name, original)
    index = 11
    replaced = before['spans'][before['refs'][index][1]][0]
    source = native['spans'][native['refs'][index][1]][0]
    if layout.sha(replaced) != '45379928f56770b62c93bc5c46d071e3b03e77e976b67dec18e01588b7d508d6':
        raise ValueError('Reviewed Serish row differs')
    validate_controls(notation(replaced), SERISH_TARGET)
    data, indexed = rebuild(name, asset, {index: encoded_text(SERISH_TARGET, 'ascii')})
    model = layout.inspect(name, data, indexed, index, widths)
    if model['status'] != 'fit' or not model['fallback_white_interior_fit']:
        raise ValueError('Serish still exceeds the original white interior')
    row = queue_row(name, index, source, SERISH_TARGET, 'reported_dialogue_layout',
                    'Serish confirms her identity and rightful place in the Soon royal family. The complete meaning fits in two lines without the original layout padding.')
    return data, row, {key: model[key] for key in ('shape','position_keys','parent_maximum_width',
                                                  'fallback_white_interior_fit')}


def add_relocations(data, original, additions):
    rows = sections(original.data)
    allocation = list(original.ph[3])
    section_offset = struct.unpack_from('<I', original.data, 32)[0]
    if (allocation[1] + allocation[4] != section_offset
            or section_offset + 40 * len(rows) != len(data)
            or any(row[1] != 8 and row[4] + row[5] > section_offset for row in rows)):
        raise ValueError('Tail relocation layout differs')
    tail = b''.join(struct.pack('<II', *entry) for entry in additions)
    del data[section_offset:]
    data.extend(tail)
    rows.append([0, 0x700000a0, 0, 0, section_offset, len(tail), 0, 1, 4, 8])
    allocation[4] += len(tail)
    headers = struct.unpack_from('<I', original.data, 28)[0]
    struct.pack_into('<8I', data, headers + 96, *allocation)
    struct.pack_into('<I', data, 32, len(data))
    struct.pack_into('<H', data, 48, len(rows))
    data.extend(b''.join(struct.pack('<10I', *row) for row in rows))


def executable(manifest):
    raw = (BASE / 'EBOOT.BIN').read_bytes()
    if layout.sha(raw) != EXE_SHA:
        raise ValueError('Unexpected 0.1.63 executable')
    report = copy.deepcopy(manifest['setup_patch'])
    elf = Elf(raw)
    original = Elf(ORIGINAL.read_bytes())
    original_refs, _ = reference_index(original)
    live_refs, _ = reference_index(elf)
    output = bytearray(raw)
    allowed = set()

    def install(rva, value):
        offset = elf.file_offset(rva, len(value))
        output[offset:offset+len(value)] = value
        allowed.update(range(rva, rva+len(value)))

    rows, edits, planned, free = [], [], [], []
    widths = layout.widths_from(BASE / 'EBOOT.BIN')
    for (table, index), target in MENU_SLOTS.items():
        slot = table + index*4
        current = elf.word(slot)
        old = cstring(elf, current)
        source = cstring(original, original.word(slot))
        destination = encoded_text(target, 'ascii') + b'\0'
        validate_controls(notation(source[:-1]), target)
        aliases = [item for item in live_refs if current <= item['address'] < current + len(old)]
        if (slot, 2) not in elf.relocs or len(aliases) != 1 or aliases[0]['sites'] != [slot]:
            raise ValueError('Menu label has another live pointer: ' + target)
        installed_alias = (table, index) == (0x962e0, 78) and old == b"Mercenary's Strength\0"
        sole_owner = installed_alias or not any(
            current <= item['address'] < current+len(old) and item['sites'] != [slot] for item in original_refs
        )
        fits = sole_owner and len(destination) <= len(old)
        if fits:
            install(current, destination.ljust(len(old), b'\0'))
            if len(destination) < len(old):
                free.append([current+len(destination), current+len(old)])
        planned.append((table, index, slot, current if fits else None, destination, target, source))
    for table, index, slot, address, destination, target, source in planned:
        if address is None:
            candidates = [span for span in free if span[1]-span[0] >= len(destination)]
            if not candidates:
                raise ValueError('No verified reclaimed label storage for: ' + target)
            span = min(candidates, key=lambda value: value[1]-value[0])
            address = span[0]
            span[0] += len(destination)
            install(address, destination)
            install(slot, struct.pack('<I', address))
        visible = target.replace('{0E}', '') if '{' not in target.replace('{0E}', '') else None
        width = sum(widths[ord(c)] for c in visible) if visible is not None else None
        if table == 0x962e0 and width > 78:
            raise ValueError('Compact move name exceeds the selected name budget')
        edits.append(dict(table=hex(table), index=index, rva=address, slot=slot, target=target, width=width))
        rows.append(queue_row('PSP_GAME/SYSDIR/EBOOT.BIN', f'{table:x}_{index}', source[:-1],
                              target, 'menu', 'Compact English for the reported menu. Original control and pointer types retained.'))

    evidence, notice_row, more_relocs = party_notice(elf, report, install)
    rows.append(notice_row)
    add_relocations(output, elf, more_relocs)
    result = bytes(output)
    candidate = Elf(result)
    coverage(result)
    if candidate.ph[:3] != elf.ph[:3] or candidate.relocs != elf.relocs + more_relocs:
        raise ValueError('Loaded storage or inherited relocations changed')
    for chunk in report['native_tail_compaction']['chunks']:
        offset = chunk['file_offset']
        chunk['output_sha256'] = layout.sha(result[offset:offset+chunk['bytes']])
    for base in (0x08804000, 0x08900000, 0x08fff000):
        before, _, _, _ = section_load(raw, base)
        after, visits, skipped, _ = section_load(result, base)
        if (skipped or visits != candidate.relocs or before[1:] != after[1:]
                or any(a != b and i not in allowed for i, (a, b) in enumerate(zip(before[0], after[0])))):
            raise ValueError('Unexpected loaded memory difference')
        for row in edits:
            if struct.unpack_from('<I', after[0], row['slot'])[0] != base + row['rva']:
                raise ValueError('Menu pointer does not relocate correctly')
        table = report['database_notice_061']['table_rva']
        entries = report['field_labels_047']['notices']
        expected = b''.join(struct.pack('<II', base+row['source_payload_rva'], base+row['target_payload_rva'])
                            for row in entries) + bytes(8)
        if after[0][table:table+len(expected)] != expected:
            raise ValueError('Notice pointers do not relocate correctly')
    report.update(version=VERSION, input_version='0.1.63', input_sha256=EXE_SHA,
                  output_sha256=layout.sha(result), output_elf_sha256=layout.sha(result),
                  elf_bytes=len(result), total_relocations=len(candidate.relocs),
                  runtime_verified=False)
    report['notice_allocation_guard'] = enforce(result, report)
    report['playtest_064'] = dict(menu=edits, party_notice=evidence, loaded_growth_bytes=0)
    return result, report, rows


def party_notice(elf, report, install):
    enforce(elf.data, report)
    native = (SOURCE / EVENT).read_bytes()
    if native != read(BASE / 'HP.CPK', [EVENT])[EVENT]:
        raise ValueError('Reviewed Episode 2 command asset changed')
    offset = 0x110b6
    source = native[offset:native.index(0, offset)+1]
    if (native[offset-2:offset] != b'\x07\0' or
            layout.sha(source) != '8716988124c94000f7bf94802ef168eeb6a69e255937747e022f4235f6613236'):
        raise ValueError('Amelia and Zelgadis notice differs')
    text = '{1A}5Amelia and Zelgadis joined!{12}{0E}'
    validate_controls(notation(source[:-1]), text)
    target = encoded_text(text, 'ascii') + b'\0'
    remap = report['database_notice_061']
    field = report['field_labels_047']
    entries = field['notices']
    helper, table = remap['helper_rva'], remap['table_rva']
    limit = helper + remap['allocation_bytes']
    slot = table + len(entries)*8
    if any(slot <= entry[f'{kind}_payload_rva'] < slot+16
           for entry in entries for kind in ('source','target')):
        raise ValueError('Next table row overlaps a notice payload')
    cursor = max(entry[f'{kind}_payload_rva']+entry[f'{kind}_payload_bytes']
                 for entry in entries for kind in ('source','target')
                 if helper <= entry[f'{kind}_payload_rva'] < limit)
    combined = source + target
    at = elf.file_offset(cursor, len(combined))
    if cursor+len(combined) > limit or any(elf.data[at:at+len(combined)]):
        raise ValueError('No safe storage for party notice')
    dest = cursor + len(source)
    install(cursor, combined)
    install(slot, struct.pack('<IIII', cursor, dest, 0, 0))
    row = dict(id='field_notice_064_amelia_zelgadis', event=EVENT, offsets=[offset],
               event_sha256=layout.sha(native), source_payload_rva=cursor,
               source_payload_bytes=len(source), source_payload_sha256=layout.sha(source),
               target_payload_rva=dest, target_payload_bytes=len(target), target=text,
               available_width_px=440, conservative_line_widths_px=[len(target[2:-3])*13])
    entries.append(row)
    field['event_occurrences'] = sum(len(entry['offsets']) for entry in entries)
    export = queue_row(EVENT, 'amelia_zelgadis', source[:-1], text, 'field_notice',
                       'Uses the established names and preserves the single native notice row.')
    return row, export, [(slot, 2), (slot+4, 2)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    manifest = json.loads((BASE / 'manifest.en.json').read_bytes())
    if manifest['dialogue_cpk_sha256'] != CPK_SHA:
        raise ValueError('Unexpected 0.1.63 archive manifest')
    elf, report, rows = executable(manifest)
    audit = report['playtest_064']
    at = Elf(elf).file_offset(report['database_notice_061']['helper_rva'])
    allocation_hash = layout.sha(elf[at:at+report['database_notice_061']['allocation_bytes']])
    report['database_notice_061']['allocation_sha256'] = allocation_hash
    next(row for row in report['field_labels_047']['placements']
         if row['name'] == 'field_notice_helper')['sha256'] = allocation_hash
    widths = layout.widths_from(BASE / 'EBOOT.BIN')
    assets, previews = {}, {}
    for name, raw in read(BASE / 'HP.CPK', [*ASSETS, *SERISH]).items():
        native = (SOURCE / name).read_bytes()
        if name in ASSETS:
            assets[name], cells, previews[name] = tabs(name, raw, native)
            details = dict(cells=cells)
        else:
            assets[name], row, details = serish(name, raw, native, widths)
            rows.append(row)
        audit[name] = dict(details, source_sha256=layout.sha(raw),
                           sha256=layout.sha(assets[name]), asset_bytes=len(assets[name]))
    print(json.dumps(audit, indent=2))
    if not args.write:
        return
    OUT.mkdir(parents=True)
    UI.mkdir(parents=True, exist_ok=True)
    (OUT/'EBOOT.BIN').write_bytes(elf)
    (OUT/'executable.en.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf8')
    QUEUE.write_text(json.dumps(dict(schema_version=1, language='en', rows=rows),
                                indent=2, ensure_ascii=False)+'\n', encoding='utf8')
    for name, preview in previews.items():
        preview.save(UI / (Path(name).stem+'_tab_preview.png'))
    argv = ['append_cpk', '--archive', str(BASE/'HP.CPK'), '--expected-sha256', CPK_SHA,
            '--version', VERSION, '--output', str(OUT/'HP.CPK'), '--write']
    for name, value in assets.items():
        path = OUT/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value)
        argv.extend(('--replace', name+'='+str(path)))
    with patch.object(sys, 'argv', argv):
        append_archive()


if __name__ == '__main__':
    main()
