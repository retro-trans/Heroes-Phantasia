"""Prepare the scoped HQ, battle tutorial, and Episode 2 corrections."""
import argparse
import copy
import json
import struct
import sys
from pathlib import Path
from unittest.mock import patch

import dialogue_layout_guard as layout
import prepare_field_labels_046 as notice_tests
from append_cpk import main as append_archive
from dialogue_tokens import validate_controls
from executable_text_patch import Elf, encoded_text
from field_ui_patch import notation
from native_menu_install_plan import cstring
from notice_allocation_guard import enforce
from prepare_database_061 import read
from prepare_relocation_019 import coverage, section_load, sections
from rebuild_dialogue import parse, rebuild

VERSION = '0.1.63'
BASE = Path('work/output/0.1.62-title-credit-vwf-4x-candidate')
OUT = Path('work/output/0.1.63-playtest-assets')
SOURCE = Path('work/source/cpk')
QUEUE = Path('work/translation/en/playtest_063.json')
HQ = ('phase/bin/p101150.bin', 'phase/bin/p101151.bin')
TUTORIAL = 'btl/skit/s999960.bin'
EVENT = 'fld/event/d09.evt'
SHA = 'd2161bca6d93861ef322abed40277596876ad614be445a35a8103acea3fb7fb7'
CPK_SHA = 'c9f2fbdd66e22143bda729d0f42ea4ae33396725eb8ff2e7e54a8ce3687f6e77'
NOTICE_SPECS = (
    ('episode_2', 0x10498, '9de45f52acfa32bbc01315cb03087a3f4f55c23daaefb1768beb470990d3dbcc',
     "{1A}2{17}2Episode 2{11}{17}2The Hero's Successor{12}{0E}"),
    ('louie_join', 0x10ac6, '1654dacc3cc348fb77a1f226689c9aad0d17840372f77de7ad0ce9f5306f4b03',
     "{1A}5Louie's group joined the party!{12}{0E}"),
)
HQ_TARGETS = {
    8: '{1C}Mitch{0E}{01}1 is the{11}{01}2,{11}you know!{12}{10}'
       "When they get serious,{11}the average cop or martial{11}artist can't touch them!{12}{0E}",
    11: '{1C}{01}1{0E}You taught me{11}how to use a spear,{12}{10}'
        'and sometimes said crazy{11}things about saving the world...{12}{0E}',
}
TUTORIAL_TARGET = (
    "{17}2At half HP or more, press the{11}{17}2fallen ally's button to revive.{11}"
    '{17}2Revive at full HP for Hero Mode{11}{17}2and two turns of invincibility.{12}{0E}'
)


def queue_row(name, index, source, target, category, notes):
    return dict(id=f'playtest_063_{Path(name).stem}_{index}', file=name,
                source=notation(source), target=target, category=category,
                status='translated', notes=notes)


def selected_dialogue():
    raws = read(BASE / 'HP.CPK', [*HQ, TUTORIAL])
    widths = layout.widths_from(BASE / 'EBOOT.BIN')
    assets, rows, evidence = {}, [], []
    for name, raw in raws.items():
        indexed = parse(name, raw)
        source = parse(name, (SOURCE / name).read_bytes())
        targets = HQ_TARGETS if name in HQ else {8: TUTORIAL_TARGET}
        edits = {index: encoded_text(target, 'ascii') for index, target in targets.items()}
        changed, parsed = rebuild(name, raw, edits)
        if name in HQ:
            # During the entrance, the game can fall back to the small Japanese
            # body at the first two keys. Use the existing final speech pose
            # throughout this owner's track, leaving portrait/timing tracks alone.
            channel, layer = layout.layer(name, raw, indexed, 8)
            position = channel + layer[14]
            keys = [struct.unpack_from('<4fI', raw, position + n * 20) for n in range(layer[13])]
            if [key[:3] for key in keys] != [(0, 382, 80), (10, 382, 80), (20, 312, 130)]:
                raise ValueError('Reviewed Mitch track differs: ' + name)
            for index in range(len(indexed['refs'])):
                if index == 8:
                    continue
                other_channel, other = layout.layer(name, raw, indexed, index)
                other_position = other_channel + other[14]
                if other[13] and position < other_position + other[13] * 20 and other_position < position + 60:
                    raise ValueError('Mitch position keys are shared')
            updated = bytearray(changed)
            for n in range(2):
                struct.pack_into('<2f', updated, position + n * 20 + 4, *keys[-1][1:3])
            changed = bytes(updated)
            for index in targets:
                result = layout.inspect(name, changed, parsed, index, widths)
                if result['status'] != 'fit':
                    raise ValueError('Reported bubble still overflows: ' + repr(result))
                evidence.append(dict(resource=name, index=index, shape=result['shape'],
                                     position=result['position'], native_layout=result['measurement_policy'],
                                     maximum_width_px=result['parent_maximum_width']))
        else:
            lines = [line[2:] for line in edits[8][:-2].split(b'\x11')]
            if len(lines) != 4 or any(len(line) * 13 > 440 for line in lines):
                raise ValueError('Centered tutorial exceeds the original four rows or safe width')
            evidence.append(dict(resource=name, index=8, maximum_width_px=max(map(len, lines)) * 13,
                                 original_centered_rows=4))
        for index, target in targets.items():
            japanese = source['spans'][source['refs'][index][1]][0]
            old_text = notation(indexed['spans'][indexed['refs'][index][1]][0])
            if name in HQ:
                validate_controls(old_text.replace('{11}', ''), target.replace('{11}', ''))
            else:
                validate_controls(notation(japanese), target)
            notes = {
                (True, 8): 'Mitch boasts about the protagonist. Retains both player substitutions and both pages. Shorter spoken lines keep the combat comparison and fit the whole-owner width.',
                (True, 11): 'The protagonist recalls their father teaching them to use a spear and telling them to save the world. Retains both pages, the trailing thought and the authored speaker anchor.',
                (False, 8): 'Keeps the half-HP threshold, assigned button, full-HP Hero Mode and two invincible turns. Preserves all four style-2 rows.',
            }[name in HQ, index]
            rows.append(queue_row(name, index, japanese, target, 'reported_layout', notes))
        assets[name] = changed
    return assets, rows, evidence


def executable(manifest):
    incoming = (BASE / 'EBOOT.BIN').read_bytes()
    if layout.sha(incoming) != SHA:
        raise ValueError('Frozen 0.1.62 executable differs')
    elf = Elf(incoming)
    report = copy.deepcopy(manifest['setup_patch'])
    remap = report['database_notice_061']
    field = report['field_labels_047']
    previous = field['notices']
    helper, table = remap['helper_rva'], remap['table_rva']
    size = remap['allocation_bytes']
    start = elf.file_offset(helper, size)
    block = bytearray(incoming[start:start + size])
    if layout.sha(block) != remap['allocation_sha256']:
        raise ValueError('Notice allocation differs')
    enforce(incoming, report)
    raw_event = read(BASE / 'HP.CPK', [EVENT])[EVENT]
    if raw_event != (SOURCE / EVENT).read_bytes():
        raise ValueError('Episode 2 event differs from original')
    old_end = table + (len(previous) + 1) * 8
    new_end = old_end + len(NOTICE_SPECS) * 8
    discovery = next(row for row in previous if row['id'] == 'field_notice_061_discovery')
    if discovery['source_payload_rva'] != old_end or new_end > discovery['target_payload_rva']:
        raise ValueError('Expanded table would overlap a live target')
    limit = helper + size
    cursor = max(row[f'{kind}_payload_rva'] + row[f'{kind}_payload_bytes']
                 for row in previous for kind in ('source', 'target')
                 if helper <= row[f'{kind}_payload_rva'] < limit)

    def place(payload):
        nonlocal cursor
        rva = cursor
        end = cursor + len(payload)
        if end > limit or any(block[cursor - helper:end - helper]):
            raise ValueError('Notice data exceeds the reviewed zero padding')
        block[cursor - helper:end - helper] = payload
        cursor = end
        return rva

    discovery['source_payload_rva'] = place(cstring(elf, old_end))
    for entry in (remap['entry'], *remap['new_notices']):
        if entry['id'] == discovery['id']:
            entry.update(discovery)
    additions, queue = [], []
    for label, offset, source_sha, target in NOTICE_SPECS:
        end = raw_event.index(0, offset) + 1
        source = raw_event[offset:end]
        if raw_event[offset-2:offset] != b'\x07\0' or layout.sha(source) != source_sha or raw_event.count(source) != 1:
            raise ValueError('Could not resolve the notice command')
        dest = encoded_text(target, 'ascii') + b'\0'
        validate_controls(notation(source[:-1]), target)
        visible = [line.removeprefix(b'\x1a2').removeprefix(b'\x1a5').removeprefix(b'\x172')
                   for line in dest[:-3].split(b'\x11')]
        if max(map(len, visible)) * 13 > 440:
            raise ValueError('Field notice exceeds safe width')
        additions.append(dict(id='field_notice_063_' + label, event=EVENT,
                              event_sha256=layout.sha(raw_event), offsets=[offset],
                              source_payload_rva=place(source), source_payload_bytes=len(source),
                              source_payload_sha256=layout.sha(source), target_payload_rva=place(dest),
                              target_payload_bytes=len(dest), target=target, available_width_px=440,
                              conservative_line_widths_px=[len(line) * 13 for line in visible]))
        queue.append(queue_row(EVENT, label, source[:-1], target, 'field_notice',
                               'Retains the original row count and formatting. Uses the established English title or character name.'))

    entries = previous + additions
    for n, row in enumerate(entries):
        struct.pack_into('<II', block, table - helper + n * 8,
                         row['source_payload_rva'], row['target_payload_rva'])
    struct.pack_into('<II', block, new_end - helper - 8, 0, 0)
    if block[:table-helper] != incoming[start:start + table-helper]:
        raise ValueError('Notice remap instructions changed')
    out = bytearray(incoming)
    out[start:start+size] = block
    added_relocs = [(table + n * 8 + side, 2)
                    for n in range(len(previous), len(entries)) for side in (0, 4)]
    section_rows = sections(incoming)
    relocation = list(elf.ph[3])
    section_offset = struct.unpack_from('<I', incoming, 32)[0]
    if (relocation[1] + relocation[4] != section_offset
            or section_offset + 40 * len(section_rows) != len(incoming)
            or any(row[1] != 8 and row[4] + row[5] > section_offset for row in section_rows)):
        raise ValueError('Original section table is not safely replaceable')
    del out[section_offset:]
    out.extend(b''.join(struct.pack('<II', *reloc) for reloc in added_relocs))
    section_rows.append([0, 0x700000a0, 0, 0, section_offset,
                         len(added_relocs) * 8, 0, 1, 4, 8])
    relocation[4] += len(added_relocs) * 8
    headers_offset = struct.unpack_from('<I', incoming, 28)[0]
    struct.pack_into('<8I', out, headers_offset + 96, *relocation)
    struct.pack_into('<I', out, 32, len(out))
    struct.pack_into('<H', out, 48, len(section_rows))
    out.extend(b''.join(struct.pack('<10I', *section) for section in section_rows))
    result = bytes(out)
    final = Elf(result)
    coverage(result)
    if final.ph[:3] != elf.ph[:3] or final.relocs != elf.relocs + added_relocs:
        raise ValueError('Loaded extents or original relocations changed')
    field.update(notices=entries, event_occurrences=sum(len(row['offsets']) for row in entries))
    remap['allocation_sha256'] = layout.sha(block)
    placement = next(row for row in field['placements'] if row['name'] == 'field_notice_helper')
    placement['sha256'] = remap['allocation_sha256']
    for chunk in report['native_tail_compaction']['chunks']:
        at = chunk['file_offset']
        chunk['output_sha256'] = layout.sha(result[at:at+chunk['bytes']])
    report.update(version=VERSION, input_version='0.1.62', input_sha256=SHA,
                  output_sha256=layout.sha(result), output_elf_sha256=layout.sha(result),
                  elf_bytes=len(result), total_relocations=len(final.relocs), runtime_verified=False)
    report['notice_allocation_guard'] = enforce(result, report)
    sources = [cstring(final, row['source_payload_rva']) for row in entries]
    original_model = notice_tests.instruction_model
    cases = []
    for base in (0x08804000, 0x08900000, 0x08fff000):
        old_loaded, _, _, _ = section_load(incoming, base)
        loaded, visited, skipped, _ = section_load(result, base)
        if skipped or visited != final.relocs or old_loaded[1:] != loaded[1:]:
            raise ValueError('Relocation or loaded segment mismatch')
        if old_loaded[0][:table] != loaded[0][:table] or old_loaded[0][helper+size:] != loaded[0][helper+size:]:
            raise ValueError('Loaded executable bytes outside notice data changed')
        mapped = [dict(row, source_payload_rva=base + row['source_payload_rva'],
                       target_payload_rva=base + row['target_payload_rva']) for row in entries]

        def model_with_table():
            model = original_model()
            execute = model['execute']
            execute.__globals__['B'] = base + helper

            def execute_table(code, regs, memory):
                memory.update({base+table+n: byte for n, byte in enumerate(loaded[0][table:new_end])})
                return execute(code, regs, memory)

            model['execute'] = execute_table
            return model

        episode = cstring(elf, report['field_ui_patch']['episode_inline_banner']['source_payload_rva'])
        with patch.object(notice_tests, 'instruction_model', model_with_table):
            cases.append(notice_tests.instruction_cases(
                bytes(loaded[0][helper:table]), base + helper, mapped, sources,
                base + field['episode_hook_continuation_rva'], episode))
    report['field_notices_063'] = dict(notices=additions, original_remap_code_exact=True,
                                      loaded_growth_bytes=0, instruction_cases=cases)
    return result, report, queue


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    manifest = json.loads((BASE / 'manifest.en.json').read_bytes())
    if manifest['dialogue_cpk_sha256'] != CPK_SHA:
        raise ValueError('Frozen archive manifest differs')
    assets, dialogue_rows, evidence = selected_dialogue()
    elf, report, notices = executable(manifest)
    report['playtest_layout_063'] = evidence
    for row in dialogue_rows + notices:
        print(row['id'], row['target'])
    print(json.dumps(dict(layouts=evidence, notice_tests=report['field_notices_063']['instruction_cases']), indent=2))
    if not args.write:
        return
    OUT.mkdir(parents=True)
    (OUT / 'EBOOT.BIN').write_bytes(elf)
    (OUT / 'executable.en.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf8')
    QUEUE.write_text(json.dumps(dict(schema_version=1, language='en', rows=dialogue_rows + notices),
                                indent=2, ensure_ascii=False) + '\n', encoding='utf8')
    argv = ['append_cpk', '--archive', str(BASE / 'HP.CPK'), '--expected-sha256', CPK_SHA,
            '--version', VERSION, '--output', str(OUT / 'HP.CPK'), '--write']
    for name, raw in assets.items():
        path = OUT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        argv.extend(('--replace', name + '=' + str(path)))
    with patch.object(sys, 'argv', argv):
        append_archive()


if __name__ == '__main__':
    main()
