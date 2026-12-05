"""Prepare English skill captions for the native battle renderer."""
import argparse
import copy
import json
import re
import struct
import zlib
from pathlib import Path

from build_menu_patch import align, relocate_code
from dialogue_layout_guard import sha
from dialogue_vwf_hooks import Block
from executable_text_patch import Elf, ORIGINAL, ORIGINAL_SHA
from font_trailer_hooks import IO, checksum
from live_vwf import Assembler, i, j, jal
from prepare_relocation_019 import coverage, section_load, sections
from unpack_cpk import utf


VERSION = '0.1.67'
BASE = Path('work/output/0.1.66-title-credit-vwf-4x-candidate')
OUTPUT = Path(f'work/output/{VERSION}-skill-subtitle-assets')
CATALOG = Path('work/translation/en/skill_subtitles.en.json')
ACTION_DIR = Path('work/source/cpk/btl/act')
BASE_SHA = 'd9a1497d05a0e7c18a5c9a497891fa51c291e6f8ab66840bd75211b6be0bc781'
VOICE_HOOK, DRAW_HOOK, EXIT_HOOK = 0xb8b0c, 0x978bc, 0xa9ad0
PLAY_VOICE, DRAW_PAUSE, EXIT_ORIGINAL = 0xd915c, 0xd3998, 0x105904
BATTLE_CONTEXT, FRAME_COUNTER = 0x3295fc, 0x290
ALLOC, FREE = 0x12815c, 0x128180


def action_cues(directory=ACTION_DIR):
    """Identify type-7 selectors in individual actions and bundled sub-actions."""
    cues = {}
    for file in sorted(directory.glob('*.bin')):
        raw = file.read_bytes()
        header_size = struct.unpack_from('<I', raw)[0]
        offsets = struct.unpack_from(f'<{header_size // 4}I', raw)
        for match in re.finditer(rb'(?<![a-zA-Z0-9_])s[0-9]{7}\0', raw):
            entry = match.start() - 12
            name = match[0][:-1].decode('ascii')
            for start in (0, *offsets[1:-2]):
                if not 0 <= start + 8 <= entry:
                    continue
                size = struct.unpack_from('<I', raw, start)[0]
                if not 8 <= size <= 128 or size % 4 or start + size > entry:
                    continue
                nested = struct.unpack_from(f'<{size // 4}I', raw, start)
                count = struct.unpack_from('<H', raw, start + size)[0]
                if not 1 <= count < len(nested):
                    continue
                types = struct.unpack_from(f'<{count}H', raw, start + size + 2)
                if any(kind == 7 and start + nested[n] == entry and
                       start + nested[n+1] >= match.end()
                       for n, kind in enumerate(types)):
                    cues.setdefault(name, set()).add(file.stem)
                    break
            else:
                raise ValueError(f'Could not validate skill voice selector {name} in {file.name}')
    if not cues:
        raise ValueError('No voiced battle actions found')
    return cues


def voice_lengths():
    """Read named audio durations from the original R22 cue sheet."""
    raw = ORIGINAL.read_bytes()
    if sha(raw) != ORIGINAL_SHA:
        raise ValueError('The original voice cue sheet requires the verified source executable')
    elf = Elf(raw)
    size = 0x50d80
    offset = elf.file_offset(0x405928, size)
    sheet = utf(raw[offset:offset+size])[1][0]
    cues = utf(sheet['CueTable'])[1]
    return {name['CueName']: cues[name['CueIndex']]['Length']
            for name in utf(sheet['CueNameTable'])[1]}


def caption_data(cues, catalog, widths):
    if set(catalog) != set(cues):
        raise ValueError(f'Caption coverage differs from the source cues: {set(catalog) ^ set(cues)}')
    index = bytearray()
    data = bytearray()
    details = []
    strings = {}
    # Keep all page lists together. Their terminators are zero-byte states.
    index_size = 12 * (len(catalog) + 1)
    strings_start = index_size + sum(8 * (len(cue['pages']) + 1) for cue in catalog.values())
    text_data = bytearray()
    for name, cue in sorted(catalog.items()):
        pages = cue['pages']
        if not pages or cue['duration_ms'] != cues[name] or not 0 < cues[name] < 60000:
            raise ValueError(f'Missing caption timing for {name}')
        index.extend(struct.pack('<8sI', name.encode('ascii'), index_size + len(data)))
        last_end_ms = 0
        for start_ms, end_ms, text in pages:
            if not last_end_ms <= start_ms < end_ms <= cue['duration_ms']:
                raise ValueError(f'Overlapping or out-of-range caption for {name}')
            lines = text.split('\n')
            if len(lines) not in (1, 2) or any(not line or line != line.strip() for line in lines):
                raise ValueError(f'Invalid subtitle line break for {name}')
            if any(not 32 <= ord(ch) <= 126 for line in lines for ch in line):
                raise ValueError(f'Unsupported subtitle character for {name}')
            width = max(sum(widths[ord(ch)] for ch in line) for line in lines)
            if width > 426:
                raise ValueError(f'Caption exceeds the native viewport for {name}: {text}')
            encoded = b'\x11'.join(line.encode('ascii') for line in lines) + b'\x0e\0'
            if encoded not in strings:
                strings[encoded] = strings_start + len(text_data)
                text_data.extend(encoded)
            x = int((480 - width) / 2)
            # Frame count since the native voice dispatch, 60 Hz.
            start, end = (round(ms * 60 / 1000) for ms in (start_ms, end_ms))
            if start >= end:
                raise ValueError(f'Caption is shorter than one frame for {name}')
            # Pack the line count above the nine-bit horizontal origin.
            data.extend(struct.pack('<4H', start, end, x | (len(lines) << 9), strings[encoded]))
            details.append(dict(cue=name, start_frame=start, end_frame=end, x=x,
                                width=round(width, 2), lines=len(lines)))
            last_end_ms = end_ms
        data.extend(bytes(8))
    return bytes(index + bytes(12) + data + text_data), details


# Allegrex register numbers and the small subset of instructions used below.
Z, V0, V1, A0, A1, A2, A3, T0, T1, T2, T3, T4, T5, T6, T7 = (0, *range(2, 16))
S0, S1, S2, S3, S5, SP, RA = 16, 17, 18, 19, 21, 29, 31
JR_RA = 0x03e00008


def address(reg, rva):
    return i(15, Z, reg, rva >> 16), i(13, reg, reg, rva)


def arithmetic(dest, left, right, op=0x21):
    return (left << 21) | (right << 16) | (dest << 11) | op


def shift(dest, source, amount, op=0):
    return (source << 16) | (dest << 11) | (amount << 6) | op


def move(dest, source):
    return arithmetic(dest, source, Z)


def voice_hook(state, load):
    h = Block()
    h.emit(*address(T6, state), i(43, T6, Z, 0))
    h.emit(i(36, A1, T0, 0), i(13, Z, T1, ord('s')))
    h.branch(5, T0, T1, 'native')
    h.emit(i(36, A1, T0, 8))
    h.branch(5, T0, Z, 'native')
    h.emit(i(35, T6, T2, 16))
    h.branch(5, T2, Z, 'lookup')
    h.emit(i(9, SP, SP, -48), i(43, SP, RA, 44),
           i(43, SP, A0, 20), i(43, SP, A1, 24), i(43, SP, A2, 28), i(43, SP, A3, 32),
           jal(load), i(57, SP, 12, 16),
           i(49, SP, 12, 16), i(35, SP, A0, 20), i(35, SP, A1, 24),
           i(35, SP, A2, 28), i(35, SP, A3, 32), i(35, SP, RA, 44), i(9, SP, SP, 48),
           *address(T6, state), i(35, T6, T2, 16))
    h.branch(4, T2, Z, 'native')
    # The type-7 selector is a C string and need not be word-aligned.
    h.label('lookup')
    h.emit(i(34, A1, T0, 3), i(38, A1, T0, 0),
           i(34, A1, T1, 7), i(38, A1, T1, 4), move(T3, T2))
    h.label('find')
    h.emit(i(35, T3, T4, 0))
    h.branch(4, T4, Z, 'native')
    h.branch(5, T4, T0, 'next')
    h.emit(i(35, T3, T5, 4))
    h.branch(4, T5, T1, 'found')
    h.label('next')
    h.emit(i(9, T3, T3, 12))
    h.branch(4, Z, Z, 'find')
    h.label('found')
    h.emit(*address(T7, BATTLE_CONTEXT), i(35, T7, T7, 0))
    h.branch(4, T7, Z, 'native')
    h.emit(i(35, T7, T4, FRAME_COUNTER), i(35, T3, T5, 8),
           arithmetic(T5, T5, T2), i(43, T6, T7, 4), i(43, T6, T4, 8),
           i(43, T6, S5, 12), i(43, T6, T5, 0))
    h.label('native')
    h.emit(j(PLAY_VOICE), 0)
    return h.finish()


def draw_hook(state, draw_text):
    h = Assembler()
    h.emit(*address(T0, state), i(35, T0, T1, 0))
    h.branch(4, T1, Z, 'native')
    # s0 is the battle scene object at this call site.
    h.emit(i(35, T0, T2, 4))
    h.branch(5, T2, S0, 'clear')
    # The battle owns each action record until its cinematic phase ends.
    h.emit(i(35, T0, T2, 12), i(35, T2, T3, 4),
           i(9, T3, T3, -10), i(11, T3, T4, 8))
    h.branch(4, T4, Z, 'clear')
    h.emit(i(35, T0, T2, 8), i(35, S0, T3, FRAME_COUNTER), arithmetic(T2, T3, T2, 0x23))
    h.label('pages')
    h.emit(i(37, T1, T3, 2))
    h.branch(4, T3, Z, 'clear')
    h.emit(arithmetic(T4, T2, T3, 0x2b))
    h.branch(5, T4, Z, 'check_start')
    h.emit(i(9, T1, T1, 8))
    h.branch(4, Z, Z, 'pages')
    h.label('check_start')
    h.emit(i(37, T1, T3, 0), arithmetic(T4, T2, T3, 0x2b))
    h.branch(5, T4, Z, 'native')
    h.emit(i(9, SP, SP, -32), i(43, SP, RA, 28), i(43, SP, A0, 24),
           i(37, T1, A0, 6), i(35, T0, T5, 16), arithmetic(A0, A0, T5),
           jal(draw_text), i(37, T1, A1, 4),
           i(35, SP, A0, 24), i(35, SP, RA, 28), j(DRAW_PAUSE), i(9, SP, SP, 32))
    h.label('clear')
    h.emit(i(43, T0, Z, 0))
    h.label('native')
    h.emit(j(DRAW_PAUSE), 0)
    return h.finish()


def scalar(reg, value):
    return i(13, Z, reg, value >> 16), shift(reg, reg, 16), i(13, reg, reg, value)


def load_table(state, path, offset, size, crc_function, crc):
    """Read one verified packet, retaining it only for the current battle."""
    h = Block()
    h.emit(i(9, SP, SP, -32), i(43, SP, RA, 28), i(43, SP, S1, 24),
           i(43, SP, S2, 20), i(43, SP, S3, 16),
           jal(ALLOC), i(13, Z, A0, size), move(S1, V0))
    h.branch(4, S1, Z, 'return')
    h.emit(*address(A0, path), i(13, Z, A1, 1), jal(IO['open']), move(A2, Z),
           move(S2, V0))
    h.branch(1, S2, Z, 'free')
    h.emit(*scalar(S3, offset), move(A0, S2), move(A1, Z), move(A2, S3), move(A3, Z),
           jal(IO['seek64']), move(T0, Z))
    h.branch(5, V0, S3, 'close_failed')
    h.branch(5, V1, Z, 'close_failed')
    h.emit(move(S3, Z))
    h.label('read')
    h.emit(move(A0, S2), arithmetic(A1, S1, S3), i(13, Z, A2, size),
           arithmetic(A2, A2, S3, 0x23), i(43, SP, A2, 12), jal(IO['read']), 0,
           arithmetic(T0, Z, V0, 0x2a))
    h.branch(4, T0, Z, 'close_failed')
    h.emit(i(35, SP, T0, 12), arithmetic(T0, T0, V0, 0x2b))
    h.branch(5, T0, Z, 'close_failed')
    h.emit(arithmetic(S3, S3, V0), i(13, Z, T0, size))
    h.branch(5, S3, T0, 'read')
    h.emit(jal(IO['close']), move(A0, S2))
    h.branch(5, V0, Z, 'free')
    h.emit(move(A0, S1), jal(crc_function), i(13, Z, A1, size), *scalar(T0, crc))
    h.branch(5, V0, T0, 'free')
    h.emit(*address(T0, state), i(43, T0, S1, 16))
    h.branch(4, Z, Z, 'return')
    h.label('close_failed')
    h.emit(jal(IO['close']), move(A0, S2))
    h.label('free')
    h.emit(jal(FREE), move(A0, S1))
    h.label('return')
    h.emit(i(35, SP, S3, 16), i(35, SP, S2, 20), i(35, SP, S1, 24),
           i(35, SP, RA, 28), JR_RA, i(9, SP, SP, 32))
    return h.finish()


def exit_hook(state):
    """Free the caption packet before native battle teardown."""
    h = Assembler()
    h.emit(*address(T0, state), i(35, T0, T1, 16), i(43, T0, Z, 0))
    h.branch(4, T1, Z, 'native')
    h.emit(i(43, T0, Z, 16), i(9, SP, SP, -48), i(43, SP, RA, 44),
           i(43, SP, A0, 20), i(43, SP, A1, 24), i(43, SP, A2, 28), i(43, SP, A3, 32),
           jal(FREE), move(A0, T1), i(35, SP, A0, 20), i(35, SP, A1, 24),
           i(35, SP, A2, 28), i(35, SP, A3, 32), i(35, SP, RA, 44), i(9, SP, SP, 48))
    h.label('native')
    h.emit(j(EXIT_ORIGINAL), 0)
    return h.finish()


def mtc1(reg, fp):
    return 0x44800000 | (reg << 16) | (fp << 11)


def as_float(reg):
    return 0x46800020 | (reg << 11) | (reg << 6)


def draw_backing():
    h = Assembler()
    h.emit(i(9, SP, SP, -16), i(43, SP, RA, 12), i(43, SP, S2, 8), move(S2, A0),
           *address(A0, 0x122628), i(9, S0, A1, 0x180), jal(0xdeec), move(A2, Z),
           jal(0x1b8048), i(9, Z, A0, 1),
           jal(0x1b7788), i(9, Z, A0, 1))
    # Draw a translucent backing. The native quad function takes width/height.
    h.emit(i(12, S2, T0, 511), shift(T2, S2, 9, 2), shift(T2, T2, 4),
           i(9, T0, T1, -7), mtc1(T1, 12), as_float(12),
           i(9, Z, T1, 207), arithmetic(T1, T1, T2, 0x23), mtc1(T1, 13), as_float(13),
           shift(T0, T0, 1), i(9, Z, T1, 494), arithmetic(T1, T1, T0, 0x23),
           mtc1(T1, 14), as_float(14),
           i(9, T2, T1, 7), mtc1(T1, 15), as_float(15),
           *address(A0, 0x122628), i(13, Z, A1, 0xe000), jal(0xdcb8), shift(A1, A1, 16),
           i(35, SP, S2, 8), i(35, SP, RA, 12), JR_RA, i(9, SP, SP, 16))
    return h.finish()


def draw_text(backing):
    h = Assembler()
    h.emit(i(9, SP, SP, -32), i(43, SP, RA, 28), i(43, SP, S1, 24), i(43, SP, S2, 20),
           i(43, SP, S3, 16), move(S1, A0), move(S2, A1), jal(backing), move(A0, A1),
           jal(0xe928c), 0, move(S3, V0), i(35, S3, T0, 0x3a0), i(43, SP, T0, 12))
    # Follow the native font calling convention with a 16 px line step.
    h.emit(jal(0x877c4), 0, move(A0, V0), move(A1, S1), i(12, S2, A2, 511),
           shift(A3, S2, 9, 2), shift(A3, A3, 4), i(9, Z, T0, 210),
           arithmetic(A3, T0, A3, 0x23), move(T0, Z), move(T1, Z),
           i(9, Z, T2, 13), i(9, Z, T3, 255), i(9, Z, T4, 16),
           jal(0x87c18), i(43, SP, T4, 0),
           i(35, SP, T0, 12), i(43, S3, T0, 0x3a0), i(35, SP, S3, 16),
           i(35, SP, S2, 20), i(35, SP, S1, 24), i(35, SP, RA, 28),
           JR_RA, i(9, SP, SP, 32))
    return h.finish()


def extend_load(elf, payload, edits, records):
    """Expand the existing supplementary segment and keep all relative offsets."""
    data = elf.data
    ph = [list(row) for row in elf.ph]
    extra = ph[2]
    rel = ph[3]
    section_rows = sections(data)
    phoff, shoff = struct.unpack_from('<II', data, 28)
    edge = extra[1] + extra[4]
    if (extra[0] != 1 or extra[4] != extra[5] or rel[1] + rel[4] != shoff
            or shoff + 40 * len(section_rows) != len(data) or edge > rel[1]):
        raise ValueError('Unexpected supplementary segment layout')
    matches = [row for row in section_rows if row[3:6] == [extra[2], extra[1], extra[4]]]
    if len(matches) != 1:
        raise ValueError('Supplementary load section is missing')
    matches[0][5] += len(payload)
    file_growth = align(len(payload), 64)
    if any(row[1] != 8 and row is not matches[0] and row[4] < edge < row[4]+row[5]
           for row in section_rows):
        raise ValueError('Expansion would split an inherited section')

    output = bytearray(data[:edge])
    for site, code in edits.items():
        if elf.word(site) != jal(code[0]) or (site, 4) not in elf.relocs:
            raise ValueError(f'Native battle call differs at {site:x}')
        struct.pack_into('<I', output, elf.file_offset(site), jal(code[1]))
    output.extend(payload.ljust(file_growth, b'\0'))
    output.extend(data[edge:shoff])
    for row in section_rows:
        if row[4] >= edge:
            row[4] += file_growth
    section_rows.append([0, 0x700000a0, 0, 0, len(output), len(records), 0,
                         section_rows.index(matches[0]), 4, 8])
    output.extend(records)
    extra[4] += len(payload)
    extra[5] = extra[4]
    rel[1] += file_growth
    rel[4] += len(records)
    for n, row in enumerate(ph):
        struct.pack_into('<8I', output, phoff + 32*n, *row)
    struct.pack_into('<I', output, 32, len(output))
    struct.pack_into('<H', output, 48, len(section_rows))
    output.extend(b''.join(struct.pack('<10I', *row) for row in section_rows))
    return bytes(output)


def resident_code(segment, checksum_rva, table, table_offset):
    start = segment[2] + segment[4]
    payload = bytearray(20)
    blocks = {}

    def append(name, code):
        rva = start + len(payload)
        blocks[name] = (rva, len(code))
        payload.extend(code)
        return rva

    path = checksum_rva + align(len(checksum()), 16)
    loader = append('load_rva', load_table(start, path, table_offset, len(table),
                                          checksum_rva, zlib.crc32(table)))
    append('voice_rva', voice_hook(start, loader))
    backing = append('backing_rva', draw_backing())
    text = append('text_rva', draw_text(backing))
    append('draw_rva', draw_hook(start, text))
    append('exit_rva', exit_hook(start))
    records = []
    for rva, size in blocks.values():
        for entry in relocate_code(payload, rva - start, size):
            offset, flags = struct.unpack('<II', entry)
            records.append((offset + segment[4], flags))
    return bytes(payload), records, {name: rva for name, (rva, _) in blocks.items()}


def prepare(catalog_file):
    executable = BASE / 'EBOOT.BIN'
    raw = executable.read_bytes()
    manifest = json.loads((BASE / 'manifest.en.json').read_bytes())
    report = copy.deepcopy(manifest['setup_patch'])
    if sha(raw) != BASE_SHA or report['output_elf_sha256'] != BASE_SHA:
        raise ValueError('This subtitle patch requires the verified 0.1.66 executable')
    elf = Elf(raw)
    extra = elf.ph[2]
    widths = struct.unpack_from('<131f', raw, elf.file_offset(report['float_width_lut_rva']))
    actions = action_cues()
    durations = voice_lengths()
    cues = {name: durations[name] for name in actions if name in durations}
    missing = sorted(actions.keys() - durations.keys())
    catalog = json.loads(catalog_file.read_bytes())['cues']
    table, pages = caption_data(cues, catalog, widths)
    state = extra[2] + extra[4]
    checksum_rva = report['font_hooks_extra']['checksum']
    prototype, proto_records, _ = resident_code(extra, checksum_rva, table, 0)
    table_offset = align(len(raw) + align(len(prototype), 64) + len(proto_records)*8 + 40, 16)
    payload, records, positions = resident_code(extra, checksum_rva, table, table_offset)
    if records != proto_records or len(payload) != len(prototype) or len(table) > 8192:
        raise ValueError('Subtitle packet coordinates or size changed')
    # The opening movie needs the native allocation beginning at 0x09f00000
    # on PPSSPP's 32 MiB PSP memory model.
    if 0x08804000 + align(state + len(payload), 256) > 0x09f00000:
        raise ValueError('Caption helpers exceed the opening movie memory boundary')
    edits = {VOICE_HOOK: (PLAY_VOICE, positions['voice_rva']),
             DRAW_HOOK: (DRAW_PAUSE, positions['draw_rva']),
             EXIT_HOOK: (EXIT_ORIGINAL, positions['exit_rva'])}
    result = extend_load(elf, payload, edits, b''.join(struct.pack('<II', *r) for r in records))
    if align(len(result), 16) != table_offset:
        raise ValueError('Unloaded subtitle packet offset differs from the native read')
    result = result.ljust(table_offset, b'\0') + table
    installed = Elf(result)
    coverage(result)
    if installed.relocs != elf.relocs + records:
        raise ValueError('Existing relocations differ')
    for base in (0x8804000, 0x8900000, 0x8fff000):
        before, _, _, _ = section_load(raw, base)
        after, _, _, _ = section_load(result, base)
        for site, (_, target) in edits.items():
            if struct.unpack_from('<I', after[0], site)[0] != jal(base + target):
                raise ValueError('Battle hook failed to relocate')
            struct.pack_into('<I', before[0], site, jal(base + target))
        if before[:2] != after[:2] or before[2] != after[2][:extra[4]]:
            raise ValueError('Unselected native loaded bytes changed')
    new_extra = installed.ph[2]
    loaded_bytes = result[new_extra[1]:new_extra[1] + new_extra[4]]
    growth = align(new_extra[2] + new_extra[4], 256) - align(extra[2] + extra[4], 256)
    report.update(version=VERSION, input_version='0.1.66', input_sha256=BASE_SHA,
                  output_sha256=sha(result), output_elf_sha256=sha(result), elf_bytes=len(result),
                  payload_bytes=new_extra[4], module_growth_bytes=new_extra[4],
                  font_native_tail_loaded_extension_bytes=new_extra[4],
                  font_native_tail_loaded_extension_sha256=sha(loaded_bytes),
                  total_relocations=len(installed.relocs), added_relocations=len(installed.relocs)-71807,
                  runtime_verified=False)
    forecast = report['memory_forecast']
    forecast['proposed_module_bytes'] += growth
    forecast['additional_recovery_vs_017'] -= growth
    forecast['forecast_after_both_requests'] -= growth
    report['skill_subtitles'] = dict(cues=len(cues),
                                     actions=len(set.union(*(actions[name] for name in cues))),
                                     selectors_without_r22_voice=missing,
                                     caption_pages=pages, catalog_sha256=sha(catalog_file.read_bytes()),
                                     state_rva=state, table_file_offset=table_offset,
                                     table_bytes=len(table), table_sha256=sha(table), **positions,
                                     new_loaded_bytes=len(payload),
                                     module_page_growth=growth, frames_per_second=60)
    return result, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    options = parser.parse_args()
    result, report = prepare(CATALOG)
    scope = report['skill_subtitles']
    print(json.dumps({**scope, 'caption_pages': len(scope['caption_pages'])}, indent=2))
    if options.write:
        OUTPUT.mkdir(parents=True, exist_ok=False)
        (OUTPUT / 'EBOOT.BIN').write_bytes(result)
        (OUTPUT / 'executable.en.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf8')


if __name__ == '__main__':
    main()
