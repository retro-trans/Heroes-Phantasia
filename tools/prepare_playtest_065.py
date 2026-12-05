"""Prepare the five Brave, Equip, Spirit and dialogue screenshot fixes."""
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
from bubble_metrics import TEMPLATE_BASE, TEMPLATE_STRIDE
from dialogue_tokens import validate_controls
from executable_text_patch import Elf, encoded_text, reference_index
from field_ui_patch import notation
from inspect_font_assets import texture, unswizzle
from native_menu_install_plan import cstring
from notice_allocation_guard import enforce
from prepare_database_061 import read
from prepare_menu_labels_052 import ASSETS, CELLS
from prepare_playtest_064 import SERISH, SOURCE
from prepare_relocation_019 import section_load
from rebuild_dialogue import parse, rebuild
from table_translation_patch import indexed
from title_stamp import FONT, swizzle

VERSION = '0.1.65'
BASE = Path('work/output/0.1.64-title-credit-vwf-4x-candidate')
OUT = Path('work/output/0.1.65-playtest-assets')
UI = Path('work/ui/menu') / VERSION
QUEUE = Path('work/translation/en/playtest_065.json')
BASE_EXE_SHA = 'cc42a572033772f0d6a9b5045608b105ffbd19af48bfad204e2f21e386b84b13'
BASE_CPK_SHA = 'eaf31cae15765047bdd40cbc9c685c533c3243a5b3455dab32d66afa254cb23f'
FIELD = 'fld/talk/f102070.bin'
SPIRIT = 'menu/Gallery/spi/IsHelp.bin'
FIELD_SHAPE = 12
FIELD_DESIGN = 142
FIELD_CENTER = (316.0, 211.0)
VIEW_SLOT = 0x949b4
VIEW_TEXT = 0x96a34
FIELD_LINE = '{1C}Princess Serish{0E}{01}1...{12}{10}Please take{11}great care...{12}{0E}'
HIDEO_LINE = "{1C}{01}1{0E}You knew{11}my dad...{12}{10}Hideo {01}0,{11}didn't you?{12}{0E}"
SPIRIT_COLOR = b'\x1600'
SPIRIT_LINE = (
    b"The name Robbers' Killer\x11strikes fear into the enemy.\x11\x11"
    b"Raises your team's Attack.\x11Lowers enemy Accuracy.\x11\x11Lasts 5 turns.\x0e"
)
TAB_KEYS = {'normal', 'special', 'accessory'}


def queue_row(name, index, source, target, category, notes):
    return dict(id=f'playtest_065_{Path(name).stem}_{index}', file=name, source=notation(source),
                target=notation(target), category=category, status='translated', notes=notes)


def confirm_unused_shape():
    checked = 0
    for name, raw in layout.resources(BASE / 'HP.CPK'):
        parsed = parse(name, raw)
        for index in range(len(parsed['refs'])):
            channel, layer = layout.layer(name, raw, parsed, index)
            if layer[5] == 3:
                shapes = (struct.unpack_from('<H', raw, channel + layer[10] + key*8 + 4)[0]
                          for key in range(layer[9]))
                if FIELD_SHAPE in shapes:
                    raise ValueError('The reserved field template is already in use: ' + name)
            checked += 1
    return checked


def field_template(elf):
    start = elf.file_offset(TEMPLATE_BASE + FIELD_DESIGN*TEMPLATE_STRIDE, TEMPLATE_STRIDE)
    design = bytearray(elf.data[start:start+TEMPLATE_STRIDE])
    count, reserved, text_x, _, speaker_x, _ = struct.unpack_from('<H5h', design)
    if (count, reserved) != (8, 0):
        raise ValueError('Expected the wide native tailless design')
    # Widen the two polygon banks around the same text center. The shape has
    # no tail, so widening it does not change a portrait/speaker tip.
    scale = 1.30
    for bank in (0x0c, 0xfc):
        for index in range(count):
            offset = bank + index*8
            x = struct.unpack_from('<f', design, offset)[0]
            struct.pack_into('<f', design, offset, x*scale)
    for offset, value in ((4, text_x), (8, speaker_x)):
        struct.pack_into('<h', design, offset, round(value*scale))
    return bytes(design)


def executable(manifest, shape_checks):
    raw = (BASE / 'EBOOT.BIN').read_bytes()
    if layout.sha(raw) != BASE_EXE_SHA:
        raise ValueError('Unexpected executable base')
    elf = Elf(raw)
    refs, _ = reference_index(elf)
    if (VIEW_SLOT, 2) not in elf.relocs or cstring(elf, elf.word(VIEW_SLOT)).decode('cp932') != '\u8868\u793a\0':
        raise ValueError('Expected untranslated display footer slot')
    if any(VIEW_TEXT <= row['address'] < VIEW_TEXT + 5 for row in refs):
        raise ValueError('The display label allocation has a relocation owner')
    view_offset = elf.file_offset(VIEW_TEXT, 5)
    if any(raw[view_offset:view_offset+5]):
        raise ValueError('The display label allocation is occupied')
    shape_rva = TEMPLATE_BASE + FIELD_SHAPE*TEMPLATE_STRIDE
    edits = {VIEW_SLOT: struct.pack('<I', VIEW_TEXT), VIEW_TEXT: b'View\0',
             shape_rva: field_template(elf)}
    changed = bytearray(raw)
    for rva, value in edits.items():
        offset = elf.file_offset(rva, len(value))
        changed[offset:offset+len(value)] = value
    new = bytes(changed)
    result = Elf(new)
    if result.relocs != elf.relocs or result.ph != elf.ph:
        raise ValueError('Executable sizes or relocation records changed')
    allowed = {rva+i for rva, data in edits.items() for i in range(len(data))}
    for base in (0x08804000, 0x08900000, 0x08fff000):
        before, _, _, _ = section_load(raw, base)
        after, visits, skipped, _ = section_load(new, base)
        if skipped or visits != elf.relocs or before[1:] != after[1:] or any(
                a != b and index not in allowed for index, (a, b) in enumerate(zip(before[0], after[0]))):
            raise ValueError('Unselected loaded memory changed')
        if struct.unpack_from('<I', after[0], VIEW_SLOT)[0] != base + VIEW_TEXT:
            raise ValueError('View label pointer failed relocation')
    report = copy.deepcopy(manifest['setup_patch'])
    report.update(version=VERSION, input_version='0.1.64', input_sha256=BASE_EXE_SHA,
                  output_sha256=layout.sha(new), output_elf_sha256=layout.sha(new), elf_bytes=len(new),
                  runtime_verified=False)
    report['notice_allocation_guard'] = enforce(new, report)
    report['playtest_065'] = dict(view_slot=VIEW_SLOT, view_rva=VIEW_TEXT, tailless_shape=FIELD_SHAPE,
                                 existing_shape_references_checked=shape_checks,
                                 template_sha256=layout.sha(edits[shape_rva]), loaded_growth_bytes=0)
    return new, report


def atlas_images(name, raw):
    tex = texture(raw, ASSETS[name][0])
    size = (tex['width'], tex['height'])
    if size != (256, 336):
        raise ValueError('Unexpected resident texture dimensions')
    palette = [tuple(tex['palette'][i:i+4]) for i in range(0, 1024, 4)]
    before = unswizzle(tex['pixels'], *size)
    pixels = bytearray(before)
    selected = [cell for cell in CELLS if cell[0].isdigit() or cell[0].startswith('radar_')
                or cell[0] in TAB_KEYS | {'hp_mod', 'front', 'back', 'max_chain', 'overcharge', 'none'}]
    sheet = Image.new('RGB', (218, 21*len(selected)), (65, 77, 92))
    draw = ImageDraw.Draw(sheet)
    proof = []
    for index, (key, (x, y, width, height), label, _) in enumerate(selected):
        # Compact labels can use most of the original cell. Keep antialias
        # coverage and use a soft offset shadow on white stat labels only.
        for pt in range(16, 7, -1):
            font = ImageFont.truetype(str(FONT), pt*4)
            left, top, right, bottom = font.getbbox(label)
            if right-left <= (width-3)*4 and bottom-top <= (height-3)*4:
                break
        else:
            raise ValueError('Label exceeds its original atlas cell: ' + label)
        large = Image.new('L', (width*4, height*4))
        u = (large.width - right + left)//2
        v = (large.height - bottom + top)//2
        ImageDraw.Draw(large).text((u-left, v-top), label, font=font, fill=255)
        mask = large.resize((width, height), Image.Resampling.LANCZOS)
        if not mask.getbbox():
            raise ValueError('Empty new label: ' + label)
        shade = 207 if key.startswith('radar_') else 255
        rgba = Image.new('RGBA', mask.size, (shade, shade, shade))
        rgba.putalpha(mask)
        if key not in TAB_KEYS:
            shadow = Image.new('RGBA', mask.size)
            shadow_layer = Image.new('RGBA', mask.size)
            shadow_layer.putalpha(mask.point(lambda alpha: round(alpha*.80)))
            shadow.paste(shadow_layer, (1, 1))
            rgba = Image.alpha_composite(shadow, rgba)

        candidates = [i for i, c in enumerate(palette)
                      if c[:3] == (255, 255, 255)] if key in TAB_KEYS else range(256)
        def premultiply(color):
            return tuple(value * color[3] / 255 for value in color[:3]) + (color[3],)

        colors = {color: min(candidates, key=lambda i: sum(
            (a-b)**2 for a, b in zip(premultiply(color), premultiply(palette[i]))))
                  for color in set(rgba.get_flattened_data())}
        old_cell, new_cell = bytearray(), bytearray()
        partial = 0
        for row in range(height):
            for column in range(width):
                at = (y+row)*size[0]+x+column
                old_cell.extend(palette[before[at]])
                pixels[at] = colors[rgba.getpixel((column,row))]
                color = palette[pixels[at]]
                new_cell.extend(color)
                partial += 0 < color[3] < 255
        if not partial:
            raise ValueError('Palette lost the new fractional coverage: ' + label)
        proof.append(dict(label=label, rectangle=[x, y, width, height], font_px=pt,
                          partial_alpha_pixels=partial))
        draw.text((2, index*21+4), label, fill=(255, 255, 255))
        for col, cell in enumerate((old_cell, new_cell)):
            tile = Image.frombytes('RGBA', (width, height), bytes(cell))
            if key in TAB_KEYS:
                alpha = tile.getchannel('A')
                tile = Image.new('RGBA', tile.size, (16, 16, 16))
                tile.putalpha(alpha)
                backing = Image.new('RGBA', tile.size, (224, 224, 224, 255))
                tile = Image.alpha_composite(backing, tile)
            sheet.paste(tile, (102 + col*76 - width//2, 2 + index*21), tile)
    at = tex['pixel_offset']
    result = raw[:at] + swizzle(pixels, *size) + raw[at+len(pixels):]
    if unswizzle(texture(result, ASSETS[name][0])['pixels'], *size) != pixels:
        raise ValueError('Resident bitmap readback differs')
    return result, proof, sheet.resize((sheet.width*3, sheet.height*3), Image.Resampling.NEAREST)


def dialogue(name, raw, widths, native_templates):
    field = name == FIELD
    index = 1 if field else 17
    old = parse(name, raw)
    current = old['spans'][old['refs'][index][1]][0]
    target = encoded_text(FIELD_LINE if field else HIDEO_LINE, 'ascii')
    original = parse(name, (SOURCE / name).read_bytes())
    source = original['spans'][original['refs'][index][1]][0]
    validate_controls(notation(current), notation(target))
    changed, parsed = rebuild(name, raw, {index: target})
    if field:
        channel, row = layout.layer(name, raw, old, index)
        shape = channel + row[10]
        position = channel + row[14]
        previous = layout.inspect(name, raw, old, index, widths)
        if (previous['shape'], row[9], row[13]) != (102, 1, 4) or any(
                key[1:3] != (355.0, 220.0) for key in previous['position_keys']):
            raise ValueError('Serish field shape or position track differs')
        other_channel, other = layout.layer(name, raw, old, 0)
        for start, end, count, offset, stride in (
                (shape, shape+8, other[9], other[10], 8),
                (position, position+80, other[13], other[14], 20)):
            other_start = other_channel + offset
            if count and start < other_start + count*stride and other_start < end:
                raise ValueError('Serish field position or shape is shared')
        edited = bytearray(changed)
        struct.pack_into('<H', edited, shape+4, FIELD_SHAPE)
        for key in range(row[13]):
            struct.pack_into('<2f', edited, position+key*20+4, *FIELD_CENTER)
        changed = bytes(edited)
        template = native_templates[FIELD_SHAPE]
        for bank in template['banks']:
            if any(not (6 <= x+FIELD_CENTER[0] <= 474 and 6 <= y+FIELD_CENTER[1] <= 252)
                   for x, y in bank):
                raise ValueError('Field bubble polygon exceeds the safe viewport')
    result = layout.inspect(name, changed, parsed, index, widths, native_templates)
    if result['status'] != 'fit' or field and not result['fallback_white_interior_fit']:
        raise ValueError('Reported dialogue exceeds available geometry: ' + repr(result))
    notes = ('Preserves Serish addressing the protagonist and urging great care. Both field pages fit the '
             'new tailless template with every supported player name width.' if field else
             'Preserves the two-page question and runtime surname. Removes the printed hash and '
             'uses English given-name order with a space before the surname.')
    return changed, result, queue_row(name, index, source, target, 'reported_dialogue', notes)


def spirit(raw, widths):
    start, end = struct.unpack_from('<2I', raw, 8)
    offsets = (*struct.unpack_from('<256I', raw, start), end-start-1024)
    blob = start+1024
    edits = {}
    old_description = None
    for index, (left, right) in enumerate(zip(offsets, offsets[1:])):
        text = raw[blob+left:blob+right].rstrip(b'\0')
        if text == b'\x0e':
            continue
        if any(byte < 32 and byte not in (0x11, 0x0e) for byte in text):
            raise ValueError('Spirit help has an unexpected control')
        if index == 30:
            if not text.startswith(b"The epithet Robbers' Killer"):
                raise ValueError('Reported Spirit record differs')
            old_description, text = text, SPIRIT_LINE
        edits[index] = b'\x11'.join(SPIRIT_COLOR+line if line not in (b'', b'\x0e') else line
                                    for line in text.split(b'\x11'))
    if old_description is None or len(edits) != 62:
        raise ValueError('Unexpected Spirit description coverage')
    line_widths = [sum(widths[c] for c in line if c >= 32) for line in SPIRIT_LINE.split(b'\x11')]
    if max(line_widths) > 245 or len(line_widths) != 7:
        raise ValueError('Reported Spirit text exceeds the panel budget')
    result = indexed(raw, edits)
    return result, dict(colored_records=len(edits), reported_record=30, line_widths_px=line_widths), \
        queue_row(SPIRIT, 30, old_description, edits[30], 'spirit_effects',
                  'Readable white help text. Retains the flavor, Attack increase, enemy Accuracy decrease and five-turn duration.')


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    if args.write and OUT.exists():
        raise ValueError('Preparation output must be fresh')
    manifest = json.loads((BASE / 'manifest.en.json').read_bytes())
    if manifest['dialogue_cpk_sha256'] != BASE_CPK_SHA:
        raise ValueError('Unexpected base archive')
    elf, report = executable(manifest, confirm_unused_shape())
    # Use the same parser and geometry path as the final build's layout guard.
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as folder:
        draft = Path(folder) / 'EBOOT.BIN'
        draft.write_bytes(elf)
        templates = layout.installed_templates(draft)
        contract = layout.runtime_contract(draft)
        widths = layout.widths_from(draft)
    assets, images = {}, {}
    proof = report['playtest_065']
    rows = [queue_row('PSP_GAME/SYSDIR/EBOOT.BIN', 149, '\u8868\u793a'.encode('cp932'), b'View',
                      'menu', 'Short footer label for toggling the Equip display.')]
    for name, raw in read(BASE / 'HP.CPK', [*ASSETS, FIELD, *SERISH, SPIRIT]).items():
        if name in ASSETS:
            assets[name], details, images[name] = atlas_images(name, raw)
            details = dict(cells=details)
        elif name == SPIRIT:
            assets[name], details, row = spirit(raw, widths)
            rows.append(row)
        else:
            assets[name], model, row = dialogue(name, raw, widths, templates)
            details = {key: model[key] for key in ('shape', 'position_keys', 'parent_maximum_width',
                                                  'fallback_white_interior_fit', 'status')}
            rows.append(row)
        proof[name] = dict(details, sha256=layout.sha(assets[name]))
    print(json.dumps(proof, indent=2))
    if not args.write:
        return
    OUT.mkdir(parents=True)
    UI.mkdir(parents=True, exist_ok=True)
    (OUT / 'EBOOT.BIN').write_bytes(elf)
    write_json(OUT / 'executable.en.json', report)
    exceptions = json.loads(layout.EXCEPTIONS.read_bytes())
    prefix = ('resource', 'reference_index')
    fixed = {(FIELD, 1), *((name, 17) for name in SERISH)}
    for key in ('records', 'retained_maximum_name_risks'):
        exceptions[key] = [row for row in exceptions[key] if tuple(row[k] for k in prefix) not in fixed]
    exceptions['runtime_contract'] = contract
    write_json(UI / 'layout_exceptions.en.json', exceptions)
    write_json(QUEUE, dict(schema_version=1, language='en', rows=rows))
    for name, image in images.items():
        image.save(UI / (Path(name).stem + '_labels.png'))
    argv = ['append_cpk', '--archive', str(BASE/'HP.CPK'), '--expected-sha256', BASE_CPK_SHA,
            '--version', VERSION, '--output', str(OUT/'HP.CPK'), '--write']
    for name, value in assets.items():
        path = OUT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value)
        argv.extend(('--replace', name+'='+str(path)))
    with patch.object(sys, 'argv', argv):
        append_archive()


if __name__ == '__main__':
    main()
