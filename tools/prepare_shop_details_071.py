"""Prepare the Spirit and Accessory Shop detail cards from v0.1.70."""
import argparse
import copy
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageFont

from append_cpk import main as append_archive
from dialogue_layout_guard import sha
from executable_text_patch import Elf, ORIGINAL, reference_index
from inspect_font_assets import texture, unswizzle
from native_menu_install_plan import cstring
from notice_allocation_guard import enforce
from prepare_database_061 import read
from prepare_menu_labels_052 import ASSETS
from title_stamp import FONT, swizzle


VERSION = '0.1.71'
BASE = Path('work/output/0.1.70-title-credit-vwf-4x-candidate')
OUT = Path(f'work/output/{VERSION}-shop-details-assets')
SPRITES = 0x3052a0
DURATION_RVA = 0x94e61
DURATION_SLOT = 0x948c4
SHOP_LAYOUT = {
    'resident/ALLResidentNML.bin': (0x4d828, '1b946b72be0b0c4fd61aebf48f06965c78e3f4144fbee8ace32c0fc2699990e1'),
    'resident/ALLResidentLIM.bin': (0x6ff48, '4499fdbd3d5090f44cceff2749bac078b232b78e4df6af1a99148b4a5d1709e0'),
}
# Native sprite IDs read by the Shop's two detail-card renderers. The first
# seven and None are also shared by other menus through the resident atlas.
LABELS = {
    0x0c: 'ATK', 0x0b: 'DEF', 0x26: 'Charm', 0x27: 'Link',
    0x0a: 'ACC', 0x29: 'Crit', 0x28: 'Dodge', 0x55: 'None',
    0x31: 'Assist Effect', 0x32: 'Field Effect', 0x33: 'Ally',
    0x34: 'Foe', 0x35: 'Owned', 0x36: 'Users', 0x6a: 'All',
}
# Serialized model nodes, beginning with the Spirit icon at index 32. The
# engine places the ally/foe stat and its arrows relative to the same node.
PLACEMENT = {
    34: ((359, 176), (359, 176)),  # Field Effect heading
    35: ((397, 193), (449, 193)),  # numeric turn count is drawn 12px left
    36: ((410, 193), (359, 193)),  # Turns label
    37: ((361, 209), (359, 209)),  # ally label, stat, arrows
    38: ((388, 225), (359, 225)),  # foe label, stat, arrows
    39: ((377, 241), (359, 241)),  # Users label
    40: ((437, 240), (437, 240)),  # user count column
}


def label_image(label, width, height, left_aligned):
    """Use consistent cap height and native-palette antialiasing."""
    scale = 4
    font = ImageFont.truetype(str(FONT), 12 * scale)
    left, top, right, bottom = font.getbbox(label)
    ink = Image.new('L', (right-left, bottom-top))
    ImageDraw.Draw(ink).text((-left, -top), label, font=font, fill=255)
    ink_width = min(ink.width, (width-4)*scale)
    if ink_width != ink.width:
        ink = ink.resize((ink_width, ink.height), Image.Resampling.LANCZOS)
    mask = Image.new('L', (width*scale, height*scale))
    cap_top = font.getbbox('H')[1]
    x = 2*scale if left_aligned else (mask.width-ink.width)//2
    y = 3*scale + top - cap_top
    if y < scale or y + ink.height > mask.height - 2*scale:
        raise ValueError(f'Label does not fit its native height: {label}')
    mask.paste(ink, (x, y))
    mask = mask.resize((width, height), Image.Resampling.LANCZOS)
    fill = Image.new('RGBA', mask.size, (255, 255, 255))
    fill.putalpha(mask)
    shadow = Image.new('RGBA', mask.size)
    softened = mask.point(lambda alpha: round(alpha*.68))
    shadow_mask = Image.new('L', mask.size)
    shadow_mask.paste(softened, (1, 1))
    shadow.putalpha(shadow_mask)
    return Image.alpha_composite(shadow, fill)


def premultiplied(color):
    red, green, blue, alpha = color
    return red*alpha/255, green*alpha/255, blue*alpha/255, alpha


def resident(name, raw, elf):
    start, expected = SHOP_LAYOUT[name]
    if sha(raw) != expected:
        raise ValueError(f'Unexpected resident input: {name}')
    offset = ASSETS[name][0]
    atlas = texture(raw, offset)
    size = atlas['width'], atlas['height']
    if size != (256, 336):
        raise ValueError(f'Unexpected resident texture dimensions: {name}')
    palette = [tuple(atlas['palette'][n:n+4]) for n in range(0, 1024, 4)]
    premult_palette = list(map(premultiplied, palette))
    pixels = bytearray(unswizzle(atlas['pixels'], *size))
    occupied, labels = set(), []
    for sprite, label in LABELS.items():
        record = elf.file_offset(SPRITES + (sprite-1)*10, 10)
        x, y, width, height, flags = struct.unpack_from('<5h', elf.data, record)
        if flags or height != 16 or not (0 <= x < x+width <= size[0] and 0 <= y < y+height <= size[1]):
            raise ValueError(f'Unexpected layout for sprite {sprite:#x}')
        canvas = label_image(label, width, height, sprite in {0x32, 0x33, 0x34, 0x36})
        indices = {}
        for rgba in set(canvas.get_flattened_data()):
            target = premultiplied(rgba)
            indices[rgba] = min(range(256), key=lambda n: sum(
                (a-b)**2 for a, b in zip(target, premult_palette[n])))
        partial = 0
        for row in range(height):
            for column in range(width):
                pixel = (y+row)*size[0] + x+column
                if pixel in occupied:
                    raise ValueError('Shop sprite rectangles overlap')
                occupied.add(pixel)
                entry = indices[canvas.getpixel((column, row))]
                pixels[pixel] = entry
                partial += 0 < palette[entry][3] < 255
        if not partial:
            raise ValueError(f'No antialiasing survived the palette for {label}')
        labels.append(dict(sprite=sprite, text=label, uv=[x, y, width, height],
                           partial_alpha_pixels=partial))

    result = bytearray(raw)
    pixel_offset = atlas['pixel_offset']
    result[pixel_offset:pixel_offset+len(pixels)] = swizzle(pixels, *size)
    for node, (before, after) in PLACEMENT.items():
        at = start + (node-32)*0x6c
        if struct.unpack_from('<fff', raw, at) != (*before, 0):
            raise ValueError(f'Shop model node {node} differs in {name}')
        struct.pack_into('<ff', result, at, *after)
    if unswizzle(texture(result, offset)['pixels'], *size) != pixels:
        raise ValueError('Swizzled label pixels differ on readback')
    return bytes(result), dict(resource=name, sha256=sha(result), labels=labels,
                               layout_nodes={node: after for node, (_, after) in PLACEMENT.items()})


def executable(raw, setup):
    elf = Elf(raw)
    original = Elf(ORIGINAL.read_bytes())
    old = cstring(original, DURATION_RVA)
    refs, _ = reference_index(original)
    owners = [row for row in refs if DURATION_RVA <= row['address'] < DURATION_RVA + len(old)]
    if ([row['sites'] for row in owners] != [[DURATION_SLOT]] or
            elf.word(DURATION_SLOT) != DURATION_RVA or cstring(elf, DURATION_RVA) != old):
        raise ValueError('Duration text owner or source changed')
    new = b'Turns\0'
    if len(new) > len(old):
        raise ValueError('Duration text exceeds its allocation')
    at = elf.file_offset(DURATION_RVA, len(old))
    result = raw[:at] + new.ljust(len(old), b'\0') + raw[at+len(old):]
    updated = Elf(result)
    if updated.ph != elf.ph or updated.relocs != elf.relocs:
        raise ValueError('Executable load ranges or relocations changed')
    report = copy.deepcopy(setup)
    for chunk in report['native_tail_compaction']['chunks']:
        offset = chunk['file_offset']
        chunk['output_sha256'] = sha(result[offset:offset+chunk['bytes']])
    report.update(version=VERSION, input_version='0.1.70', input_sha256=sha(raw),
                  output_sha256=sha(result), output_elf_sha256=sha(result),
                  elf_bytes=len(result), runtime_verified=False)
    report['notice_allocation_guard'] = enforce(result, report)
    report['shop_details_071'] = dict(duration='Turns', duration_slot=DURATION_SLOT,
                                      loaded_growth_bytes=0)
    return result, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    manifest = json.loads((BASE/'manifest.en.json').read_bytes())
    raw = (BASE/'EBOOT.BIN').read_bytes()
    archive = BASE/'HP.CPK'
    if sha(raw) != manifest['output_elf_sha256']:
        raise ValueError('Baseline executable disagrees with its build manifest')
    updated, report = executable(raw, manifest['setup_patch'])
    resources = {name: resident(name, data, Elf(raw))
                 for name, data in read(archive, SHOP_LAYOUT).items()}
    report['shop_details_071']['resident'] = [proof for _, proof in resources.values()]
    print(json.dumps(report['shop_details_071'], indent=2))
    if not args.write:
        return
    OUT.mkdir(parents=True, exist_ok=False)
    (OUT/'EBOOT.BIN').write_bytes(updated)
    (OUT/'executable.en.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf8')
    command = ['append_cpk', '--archive', str(archive), '--expected-sha256',
               manifest['dialogue_cpk_sha256'], '--version', VERSION,
               '--output', str(OUT/'HP.CPK'), '--write']
    for name, (data, _) in resources.items():
        target = OUT/Path(name).name
        target.write_bytes(data)
        command.extend(['--replace', f'{name}={target}'])
    with patch.object(sys, 'argv', command):
        append_archive()
    if read(OUT/'HP.CPK', resources) != {name: data for name, (data, _) in resources.items()}:
        raise ValueError('Installed Shop resources differ from the prepared files')


if __name__ == '__main__':
    main()
