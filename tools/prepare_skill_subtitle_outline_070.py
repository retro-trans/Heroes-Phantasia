"""Replace the installed skill caption's panel with a low outlined caption."""
import argparse
import copy
import json
from pathlib import Path
import struct

from dialogue_layout_guard import sha
from dialogue_vwf_hooks import Block
from executable_text_patch import Elf
from live_vwf import i, jal
from notice_allocation_guard import enforce
from prepare_relocation_019 import coverage, section_load, sections
from prepare_skill_subtitles import (
    A0, A1, A2, A3, JR_RA, RA, S1, S2, S3, S5, SP,
    T0, T1, T2, T3, T4, V0, Z, arithmetic, move, shift,
)


VERSION = '0.1.70'
BASE = Path('work/output/0.1.69-title-credit-vwf-4x-candidate')
OUT = Path(f'work/output/{VERSION}-subtitle-style-assets')
LAST_LINE_Y = 241
LINE_STEP = 16
OUTLINE = ((-1, 0), (1, 0), (0, -1), (0, 1))
OUTLINE_PALETTE = 5
FILL_PALETTE = 0
FONT_STATE = 0xe928c
DRAW_FONT = 0x87c18
S4 = 20


def outline_text():
    """Use four one-pixel offsets and draw the white fill last."""
    passes = (*OUTLINE, (0, 0))
    packed = sum(((x+1) | ((y+1) << 2)) << (n*4)
                 for n, (x, y) in enumerate(passes))
    h = Block()
    h.emit(i(9, SP, SP, -48), i(43, SP, RA, 44))
    for n, reg in enumerate((S1, S2, S3, S4, S5), 4):
        h.emit(i(43, SP, reg, n*4))
    h.emit(move(S1, A0), i(12, A1, S2, 511),
           shift(S3, A1, 9, 2), shift(S3, S3, 4),
           i(9, Z, T0, LAST_LINE_Y + LINE_STEP),
           arithmetic(S3, T0, S3, 0x23),
           jal(FONT_STATE), i(15, Z, S5, packed >> 16),
           i(13, S5, S5, packed), move(S4, V0),
           i(35, S4, T0, 0x3a0), i(43, SP, T0, 12))
    h.label('pass')
    h.emit(i(12, S5, T0, 3), arithmetic(A2, S2, T0), i(9, A2, A2, -1),
           shift(T0, S5, 2, 2), i(12, T0, T0, 3),
           arithmetic(A3, S3, T0), i(9, A3, A3, -1),
           i(14, S5, T1, 5), i(9, Z, T0, FILL_PALETTE),
           i(9, Z, T4, OUTLINE_PALETTE),
           arithmetic(T0, T4, T1, 0x0b),  # movn uses the outline palette before the center pass.
           move(A0, Z), move(A1, S1), move(T1, Z),
           i(9, Z, T2, 13), i(9, Z, T3, 255), i(9, Z, T4, LINE_STEP),
           jal(DRAW_FONT), i(43, SP, T4, 0), shift(S5, S5, 4, 2))
    h.branch(5, S5, Z, 'pass')
    h.emit(i(35, SP, T0, 12), i(43, S4, T0, 0x3a0))
    for n, reg in enumerate((S1, S2, S3, S4, S5), 4):
        h.emit(i(35, SP, reg, n*4))
    h.emit(i(35, SP, RA, 44), JR_RA, i(9, SP, SP, 48))
    return h.finish()


def replace_caption_relocations(elf, output, first, last, code):
    """Replace only the retired draw instructions' relocation entries."""
    intervals = coverage(elf.data)
    rows = sections(elf.data)
    extra_rva = elf.ph[2][2]

    def in_region(record):
        offset, flags = record
        return flags >> 8 == 2 and first <= extra_rva+offset < last

    new_calls = []
    for offset, (word,) in enumerate(struct.iter_unpack('<I', code)):
        if word >> 26 == 3:
            new_calls.append((first+offset*4-extra_rva, 0x204))
    if len(new_calls) != 2:
        raise ValueError('Expected only font state and text draw calls')
    program = list(elf.ph[3])
    table = bytearray()
    expected = []
    replaced = 0
    touched = 0
    for index, start, end, _ in intervals:
        records = elf.relocs[start//8:end//8]
        count = sum(in_region(record) for record in records)
        if count:
            touched += 1
            replaced += count
            first_record = next(n for n, record in enumerate(records) if in_region(record))
            records = records[:first_record] + new_calls + [
                record for record in records[first_record:] if not in_region(record)
            ]
        rows[index][4:6] = [program[1]+len(table), len(records)*8]
        table.extend(b''.join(struct.pack('<II', *record) for record in records))
        expected.extend(records)
    if touched != 1 or replaced != 12 or len(table) >= program[4]:
        raise ValueError('Installed subtitle relocation slice differs')
    output[program[1]:program[1]+program[4]] = table.ljust(program[4], b'\0')
    program[4] = len(table)
    phoff, shoff = struct.unpack_from('<II', output, 28)
    struct.pack_into('<8I', output, phoff+96, *program)
    for index, row in enumerate(rows):
        struct.pack_into('<10I', output, shoff+index*40, *row)
    return expected, new_calls


def prepare():
    manifest = json.loads((BASE/'manifest.en.json').read_bytes())
    report = copy.deepcopy(manifest['setup_patch'])
    raw = (BASE/'EBOOT.BIN').read_bytes()
    if manifest['version'] != '0.1.69' or sha(raw) != manifest['output_elf_sha256']:
        raise ValueError('Reviewed 0.1.69 executable differs')
    elf = Elf(raw)
    scope = report['skill_subtitles']
    first, previous_text, last = (scope[key] for key in ('backing_rva', 'text_rva', 'draw_rva'))
    last_draw = scope['exit_rva']
    extra = elf.ph[2]
    target_calls = [
        extra[2]+offset for offset, flags in elf.relocs if flags == 0x204
        and last <= extra[2]+offset < last_draw and elf.word(extra[2]+offset) == jal(previous_text)
    ]
    if len(target_calls) != 1 or first >= previous_text or previous_text >= last:
        raise ValueError('Original caption draw chain differs')
    for page in scope['caption_pages']:
        end = LAST_LINE_Y+LINE_STEP+1
        top = LAST_LINE_Y-(page['lines']-1)*LINE_STEP-1
        if not (0 < page['x']-1 and page['x']+page['width']+1 < 480 and 0 <= top < end <= 272):
            raise ValueError('Outlined page exceeds the PSP screen')

    code = outline_text()
    if len(code) > last-first:
        raise ValueError('Outlined captions exceed the existing draw allocation')
    output = bytearray(raw)
    outline_offset = elf.file_offset(first, last-first)
    output[outline_offset:outline_offset+last-first] = code.ljust(last-first, b'\0')
    call = target_calls[0]
    struct.pack_into('<I', output, elf.file_offset(call), jal(first))
    expected, new_calls = replace_caption_relocations(elf, output, first, last, code)
    result = bytes(output)
    candidate = Elf(result)
    coverage(result)
    if candidate.ph[:3] != elf.ph[:3] or candidate.relocs != expected:
        raise ValueError('Loaded footprint or retained relocation records differ')
    packet_start = scope['table_file_offset']
    packet_end = packet_start+scope['table_bytes']
    if result[packet_start:packet_end] != raw[packet_start:packet_end]:
        raise ValueError('Skill subtitle text or timing packet changed')

    for base in (0x08804000, 0x08900000, 0x08fff000):
        old, _, _, _ = section_load(raw, base)
        new, visited, skipped, _ = section_load(result, base)
        wanted = bytearray(code.ljust(last-first, b'\0'))
        for (offset, _), target in zip(new_calls, (FONT_STATE, DRAW_FONT), strict=True):
            struct.pack_into('<I', wanted, extra[2]+offset-first, jal(base+target))
        old[2][first-extra[2]:last-extra[2]] = wanted
        struct.pack_into('<I', old[2], call-extra[2], jal(base+first))
        if old != new or visited != expected or skipped:
            raise ValueError('Unrelated loaded bytes changed')

    scope.pop('backing_rva')
    scope.update(text_rva=first, presentation=dict(placement_y=LAST_LINE_Y,
                 line_step=LINE_STEP, outline_px=1, outline_offsets=OUTLINE,
                 background_panel=False, native_render_passes=5, code_bytes=len(code)))
    loaded = result[extra[1]:extra[1]+extra[4]]
    report.update(version=VERSION, input_version=manifest['version'], input_sha256=sha(raw),
                  output_sha256=sha(result), output_elf_sha256=sha(result),
                  elf_bytes=len(result), total_relocations=len(expected),
                  added_relocations=len(expected)-report['original_relocations'],
                  font_native_tail_loaded_extension_sha256=sha(loaded), runtime_verified=False)
    report['notice_allocation_guard'] = enforce(result, report)
    return result, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result, report = prepare()
    print(json.dumps(report['skill_subtitles']['presentation'], indent=2))
    if args.write:
        OUT.mkdir(parents=True, exist_ok=False)
        (OUT/'EBOOT.BIN').write_bytes(result)
        (OUT/'executable.en.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf8')


if __name__ == '__main__':
    main()
