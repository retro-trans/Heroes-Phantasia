"""Localize native Member controls and restore Shop confirmation choices."""
import argparse
import copy
import json
from pathlib import Path
import re
import struct

from dialogue_layout_guard import sha, widths_from
from dialogue_tokens import validate_controls
from executable_text_patch import Elf, ORIGINAL, encoded_text, reference_index
from field_ui_patch import notation
from native_menu_install_plan import cstring
from notice_allocation_guard import enforce
from prepare_relocation_019 import coverage, section_load


VERSION = '0.1.69'
BASE = Path('work/output/0.1.68-title-credit-vwf-4x-candidate')
OUT = Path(f'work/output/{VERSION}-member-shop-assets')
CATALOG = Path('work/translation/en/member_shop_069.en.json')
SHOP_CHOICES = 0x306730
MENU_LABELS = 0x94760
POOL_START = 0x96a70
POOL_END = 0x96a91


def prepare():
    manifest = json.loads((BASE/'manifest.en.json').read_bytes())
    report = copy.deepcopy(manifest['setup_patch'])
    catalog = json.loads(CATALOG.read_bytes())
    raw = (BASE/'EBOOT.BIN').read_bytes()
    if sha(raw) != manifest['output_elf_sha256'] or catalog['schema_version'] != 1:
        raise ValueError('Baseline executable or catalog version differs')
    elf, original = Elf(raw), Elf(ORIGINAL.read_bytes())
    refs, _ = reference_index(elf)
    data = bytearray(raw)
    edits = []
    patches = {}
    remaining = report['menu_labels_052']['remaining_pool_ranges']
    pool = next((span for span in remaining if span[0] <= POOL_START and POOL_END <= span[1]), None)
    offset = elf.file_offset(POOL_START, POOL_END-POOL_START)
    if (pool is None or any(raw[offset:offset+POOL_END-POOL_START])
            or any(POOL_START <= owner['address'] < POOL_END for owner in refs)):
        raise ValueError('Member storage is occupied')
    reusable = [[POOL_START, POOL_END]]
    queued = []
    widths = widths_from(BASE/'EBOOT.BIN')

    def write(rva, payload):
        if any(rva < old + len(value) and old < rva + len(payload) for old, value in patches.items()):
            raise ValueError(f'Overlapping edit at {rva:x}')
        offset = elf.file_offset(rva, len(payload))
        data[offset:offset+len(payload)] = payload
        patches[rva] = payload

    for group in ('member_labels', 'member_prompts'):
        max_width = 158 if group == 'member_labels' else 448
        for address_key, target in catalog[group].items():
            slot = int(address_key, 16)
            source = elf.word(slot)
            old = cstring(elf, source)
            owners = [r for r in refs if source <= r['address'] < source + len(old)]
            if (elf.word(slot) != original.word(slot) or cstring(original, source) != old
                    or len(owners) != 1 or owners[0]['kind'] != 'R_MIPS_32'
                    or owners[0]['sites'] != [slot] or (slot, 2) not in elf.relocs):
                raise ValueError(f'Unproved original text ownership at {slot:x}')
            validate_controls(notation(old[:-1]), target)
            payload = encoded_text(target, 'ascii') + b'\0'
            visible_rows = target.split('{11}')
            visible = [re.sub(r'\{(?:1A|17)\}\d|\{16\}\d\d|\{0E\}', '', row) for row in visible_rows]
            width = max(sum(widths[ord(c)] for c in row) for row in visible)
            if width > max_width:
                raise ValueError(f'Member label exceeds its fitted width at {slot:x}')
            if len(payload) <= len(old):
                write(source, payload)
                if len(payload) < len(old):
                    reusable.append([source+len(payload), source+len(old)])
                edits.append(dict(slot=slot, address=source, target=target, width_px=width, group=group))
            else:
                queued.append((slot, payload, target, width, group))

    for slot, payload, target, width, group in sorted(queued, key=lambda row: -len(row[1])):
        span = min((v for v in reusable if v[1]-v[0] >= len(payload)),
                   key=lambda v: v[1]-v[0], default=None)
        if span is None:
            raise ValueError(f'No retired Member text slot for {target}')
        dest = span[0]
        span[0] += len(payload)
        write(dest, payload)
        write(slot, struct.pack('<I', dest))
        edits.append(dict(slot=slot, address=dest, target=target, width_px=width, group=group))
    for start, end in reusable:
        if start < end:
            write(start, bytes(end-start))

    pool[1] = POOL_START
    # This modal's stock renderer calls the multibyte decoder directly.
    # Its second mode already uses the native fullwidth English Yes/No glyphs.
    choices = [elf.word(SHOP_CHOICES+index*4) for index in range(4)]
    choice_refs = [owner for owner in refs if SHOP_CHOICES <= owner['address'] < SHOP_CHOICES+16]
    if choices != [119, 120, 121, 122] or [row['sites'] for row in choice_refs] != [
            [0x92284, 0x92288], [0x922e8, 0x922ec]]:
        raise ValueError('Shop confirmation table or consumers changed')
    for index, (ascii_slot, native_slot) in enumerate(zip(choices[:2], choices[2:])):
        ascii_text = cstring(elf, elf.word(MENU_LABELS+ascii_slot*4))[:-1]
        native = cstring(elf, elf.word(MENU_LABELS+native_slot*4))[:-1]
        expected = catalog['shop_choices'][index]
        if (ascii_text != expected.encode('ascii')
                or native.decode('cp932') != ''.join(chr(ord(c)+0xfee0) for c in expected)):
            raise ValueError('Unexpected Shop choice payload')
    choice_bytes = struct.pack('<II', *choices[2:])
    write(SHOP_CHOICES, choice_bytes)

    result = bytes(data)
    updated = Elf(result)
    coverage(result)
    if updated.ph != elf.ph or updated.relocs != elf.relocs:
        raise ValueError('Unexpected loaded extent or relocation changes')

    allowed = {addr+n for addr, val in patches.items() for n in range(len(val))}
    for base in (0x08804000, 0x08900000, 0x08fff000):
        old_memory, _, _, _ = section_load(raw, base)
        memory, visited, skipped, _ = section_load(result, base)
        if (skipped or visited != updated.relocs or old_memory[1:] != memory[1:]
                or any(a != b and n not in allowed for n, (a, b)
                       in enumerate(zip(old_memory[0], memory[0])))):
            raise ValueError('Unrelated loaded bytes changed')
        for row in edits:
            at = row['address']
            if (struct.unpack_from('<I', memory[0], row['slot'])[0] != base+at
                    or memory[0][at:memory[0].index(0, at)+1] != encoded_text(row['target'], 'ascii')+b'\0'):
                raise ValueError('Member label failed relocated readback')
        if memory[0][SHOP_CHOICES:SHOP_CHOICES+8] != choice_bytes:
            raise ValueError('Shop choice IDs changed during relocation')

    for chunk in report['native_tail_compaction']['chunks']:
        offset = chunk['file_offset']
        chunk['output_sha256'] = sha(result[offset:offset+chunk['bytes']])
    report.update(version=VERSION, input_version=manifest['version'], input_sha256=sha(raw),
                  output_sha256=sha(result), output_elf_sha256=sha(result), elf_bytes=len(result),
                  total_relocations=len(updated.relocs),
                  added_relocations=len(updated.relocs)-report['original_relocations'],
                  runtime_verified=False)
    report['notice_allocation_guard'] = enforce(result, report)
    report['member_shop_069'] = dict(member=edits, shop_choices=catalog['shop_choices'],
                                    shop_choice_table=SHOP_CHOICES, native_choice_ids=choices[2:],
                                    loaded_growth_bytes=0)
    return result, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result, report = prepare()
    print(json.dumps(report['member_shop_069'], indent=2))
    if args.write:
        OUT.mkdir(parents=True, exist_ok=False)
        (OUT/'EBOOT.BIN').write_bytes(result)
        (OUT/'executable.en.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf8')


if __name__ == '__main__':
    main()
