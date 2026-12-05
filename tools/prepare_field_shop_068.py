"""Install episode and field notices, Shop prompts, and Voice item names."""
import argparse
from collections import Counter, defaultdict
import copy
import json
from pathlib import Path
import re
import struct
import sys
from unittest.mock import patch

from append_cpk import main as append_archive
from build_menu_patch import align
from dialogue_layout_guard import sha
from dialogue_tokens import control_signature, tokenize_bytes
from dialogue_vwf_hooks import Block, r
from executable_text_patch import Elf, ORIGINAL, encoded_text, reference_index
from live_vwf import i, j
from native_menu_install_plan import cstring
from notice_allocation_guard import enforce
from prepare_database_061 import read
from prepare_relocation_019 import coverage, section_load, sections


VERSION = '0.1.68'
BASE = Path('work/output/0.1.67-title-credit-vwf-4x-candidate')
OUT = Path(f'work/output/{VERSION}-field-shop-assets')
SOURCE = Path('work/source/cpk')
CATALOG = Path('work/translation/en/field_shop_068.en.json')
HOOK = 0x8011c
MARKER = b'~H8'
EXCLUDED = {('d20.evt', 0xbb1c), ('d22.evt', 0xe4de), ('d92.evt', 0xb174)}
VOICE_STRIDE, VOICE_NAME_OFFSET, VOICE_NAME_BYTES = 0x134, 0x1c, 0x14
SHOP_SLOTS = {0x94974, *range(0x954e0, 0x95500, 4)}
PAGE_WIDTH = 455


def inventory_notice(raw):
    for match in re.finditer(rb'\x07\0\x1a[0-9]', raw):
        start = match.start() + 2
        end = raw.find(b'\0', start, start + 2001)
        if end >= 0 and raw[start:end].endswith(b'\x12\x0e'):
            yield start, raw[start:end]


def native_controls(raw):
    return [entry for entry in control_signature(tokenize_bytes(raw))
            if entry[0] not in (0x11, 0x17)]


def measure(text):
    result = 0
    for token in tokenize_bytes(text):
        if token.kind == 'latin':
            result += 13
        elif token.code == 1:
            result += 17*13
        elif token.code == 2 and token.argument == b'7006':
            result += len('Forest of Encounters')*13
        elif token.kind != 'control':
            raise ValueError('Unmodeled field notice glyph or control')
        elif token.code not in (0x12, 0x0e, 0x17, 0x1a):
            raise ValueError('Unmodeled field notice selector')
    return result


def wrap_notice(target):
    """Keep page and style controls while packing lines for the native banner."""
    pages, widths = [], []
    for page in target.split(b'\x10'):
        packed = []
        for line in page.split(b'\x11'):
            header = re.match(rb'(?:\x1a[0-9])?(\x17[0-9])?', line)
            first = header[0]
            rest = header[1] or b''
            parts = line[len(first):].split()
            current = first
            has_word = False
            for word in parts:
                join = b' ' if has_word else b''
                if has_word and measure(current + join + word) > PAGE_WIDTH:
                    packed.append(current)
                    current = rest + word
                else:
                    current += join + word
                has_word = True
            if not has_word:
                raise ValueError('Empty banner line')
            packed.append(current)
        advances = [measure(line) for line in packed]
        if len(packed) > 4 or max(advances) > PAGE_WIDTH or min(advances) <= 0:
            raise ValueError('Banner cannot fit its field panel')
        pages.append(b'\x11'.join(packed))
        widths.append(advances)
    return b'\x10'.join(pages), widths


def offset_bytes(delta):
    if not 8 <= delta < (1 << 18):
        raise ValueError('Notice target lies outside its same-resource forward range')
    return bytes(32 + (delta >> shift & 63) for shift in (12, 6, 0))


def events(catalog, archive):
    grouped = defaultdict(dict)
    for row in catalog:
        if row['offset'] in grouped[row['resource']]:
            raise ValueError('Duplicate field notice')
        grouped[row['resource']][row['offset']] = row
    resources = sorted(p.relative_to(SOURCE).as_posix() for p in (SOURCE/'fld/event').glob('*.evt'))
    originals = read(archive, resources)
    evidence, output = [], {}
    for name, original in originals.items():
        indexed = {site: raw for site, raw in inventory_notice(original)
                   if (Path(name).name, site) not in EXCLUDED}
        if set(indexed) != set(grouped[name]):
            raise ValueError('Field notice coverage differs: ' + name)
        if not indexed:
            continue
        modified = bytearray(original)
        marks = []
        for site, raw in indexed.items():
            row = grouped[name][site]
            if sha(raw+b'\0') != row['source_sha256']:
                raise ValueError('Field notice source differs: ' + name)
            english, widths = wrap_notice(encoded_text(row['target'], 'ascii'))
            if native_controls(raw) != native_controls(english) or not english.startswith(raw[:2]):
                raise ValueError(f'Field notice changed a semantic control in {name} at {site:x}')
            target = len(modified)
            marker = raw[:2] + MARKER + offset_bytes(target-site)
            # The command reader keeps the old NUL position and its next opcode.
            # The constructor resolves the translation before measuring or allocating rows.
            skeleton = b''.join(token.data for token in tokenize_bytes(raw)[1:]
                                if token.kind == 'control')
            if len(marker) + len(skeleton) > len(raw):
                raise ValueError('Inline marker cannot preserve native controls')
            modified[site:site+len(raw)] = marker + skeleton.rjust(len(raw)-len(marker), b' ')
            modified.extend(english+b'\0')
            if modified[site+len(raw)] or modified[site-2:site]!=b'\x07\0':
                raise ValueError('Field command boundary changed')
            marks.append((site, len(raw)))
            evidence.append(dict(resource=name, source_offset=site, english_offset=target,
                                 category=row['category'], page_widths=widths,
                                 target_bytes=len(english)+1, target_sha256=sha(english+b'\0')))
        masked = bytearray(modified[:len(original)])
        for start, length in marks:
            masked[start:start+length] = original[start:start+length]
        if masked != original:
            raise ValueError('Event opcode, other text, or existing pointer changed')
        output[name] = bytes(modified)
    return output, evidence


def voice_list(catalog, archive):
    names = sorted(p.relative_to(SOURCE).as_posix()
                   for p in (SOURCE/'menu/Gallery/voi').glob('Iv*Help.bin'))
    used, output, evidence = Counter(), {}, []
    for name, raw in read(archive, names).items():
        start, end = struct.unpack_from('<2I', raw, 8)
        count = struct.unpack_from('<I', raw, start)[0]
        consumed = start + 4 + count*VOICE_STRIDE
        if end != len(raw) or not 0 <= end-consumed < 16 or any(raw[consumed:]):
            raise ValueError('Voice Help row boundaries differ: ' + name)
        data = bytearray(raw)
        for index in range(count):
            at = start + 4 + index*VOICE_STRIDE + VOICE_NAME_OFFSET
            slot = raw[at:at+VOICE_NAME_BYTES]
            name_bytes = slot.split(b'\0', 1)[0]
            key = sha(name_bytes+b'\0')
            if not name_bytes or key not in catalog:
                raise ValueError(f'Missing Voice name in {name} row {index}')
            english = encoded_text(catalog[key], 'ascii')
            if len(english) >= VOICE_NAME_BYTES or control_signature(tokenize_bytes(name_bytes)) != (
                    control_signature(tokenize_bytes(english))):
                raise ValueError('Voice name exceeds its slot or loses its player-name selector')
            data[at:at+VOICE_NAME_BYTES] = (english+b'\0').ljust(VOICE_NAME_BYTES, b'\0')
            used[key] += 1
        evidence.append(dict(resource=name, entries=count))
        output[name] = bytes(data)
    if set(used) != set(catalog):
        raise ValueError('Voice catalog contains extra or missing names')
    return output, evidence


def notice_hook():
    """Resolve the exact inline marker before the native row allocator."""
    h = Block()
    h.emit(i(9,29,29,-16))
    for n, reg in enumerate((8,9,10,11)):
        h.emit(i(43,29,reg,n*4))
    for offset, char in ((0,0x1a), *enumerate(MARKER, 2)):
        h.emit(i(36,4,8,offset), i(13,0,9,char))
        h.branch(5,8,9,'restore')
    h.emit(i(9,4,10,5), i(13,0,8,0), i(9,4,11,8))
    h.label('digits')
    h.emit(i(36,10,9,0), i(9,9,9,-32), i(11,9,9,64))
    h.branch(4,9,0,'restore')
    h.emit(i(36,10,9,0), i(9,9,9,-32),
           r(0,8,8,0,6), r(8,9,8,0x25), i(9,10,10,1))
    h.branch(5,10,11,'digits')
    h.emit(i(11,8,9,8))
    h.branch(5,9,0,'restore')
    h.emit(r(4,8,8), i(36,8,9,0), i(13,0,10,0x1a))
    h.branch(5,9,10,'restore')
    h.emit(r(8,0,4))
    h.label('restore')
    for n, reg in enumerate((8,9,10,11)):
        h.emit(i(35,29,reg,n*4))
    h.emit(i(9,29,29,16), i(49,29,20,8), j(HOOK+8), i(43,16,0,8))
    return h.finish()


def add_hook(elf, data):
    """Keep existing file offsets, including the unloaded skill caption packet."""
    loads = [list(row) for row in elf.ph]
    code = notice_hook()
    segment = loads[2]
    rva = segment[2] + segment[4]
    if align(rva+len(code),256) != align(rva,256):
        raise ValueError('Field notice hook would increase the tested startup memory footprint')
    if (elf.word(HOOK), elf.word(HOOK+4)) != (i(49,29,20,8), i(43,16,0,8)):
        raise ValueError('Native field constructor differs')
    struct.pack_into('<II', data, elf.file_offset(HOOK,8), j(rva), 0)
    rows = sections(elf.data)
    segment_rows = [row for row in rows if row[3:6] == [segment[2],segment[1],segment[4]]]
    if len(segment_rows) != 1:
        raise ValueError('Supplementary native code section differs')
    payload = elf.data[segment[1]:segment[1]+segment[4]] + code
    segment[1] = align(len(data),64)
    data.extend(bytes(segment[1]-len(data)))
    data.extend(payload)
    segment[4] = segment[5] = len(payload)
    segment_rows[0][4:6] = [segment[1], len(payload)]
    reloc = loads[3]
    prior_start = reloc[1]
    reloc[1] = align(len(data),16)
    data.extend(bytes(reloc[1]-len(data)))
    data.extend(elf.data[prior_start:prior_start+reloc[4]])
    for row in rows:
        if row[1] == 0x700000a0:
            row[4] += reloc[1]-prior_start
    new_records = [(HOOK,4), (rva-segment[2]+len(code)-8,0x204)]
    rows.append([0,0x700000a0,0,0,len(data),16,0,rows.index(segment_rows[0]),4,8])
    data.extend(struct.pack('<4I', *(value for pair in new_records for value in pair)))
    reloc[4] += 16
    phoff = struct.unpack_from('<I',data,28)[0]
    struct.pack_into('<8I',data,phoff+64,*segment)
    struct.pack_into('<8I',data,phoff+96,*reloc)
    struct.pack_into('<I',data,32,len(data))
    struct.pack_into('<H',data,48,len(rows))
    data.extend(b''.join(struct.pack('<10I',*row) for row in rows))
    if Elf(bytes(data)).relocs != elf.relocs + new_records:
        raise ValueError('Inherited relocation records changed')
    coverage(bytes(data))
    return rva, payload, len(code)


def executable(catalog, before):
    raw = (BASE/'EBOOT.BIN').read_bytes()
    if sha(raw) != before['output_elf_sha256']:
        raise ValueError('Verified 0.1.67 executable differs')
    old = Elf(raw)
    source = Elf(ORIGINAL.read_bytes())
    refs, _ = reference_index(old)
    data = bytearray(raw)
    edits = []
    if {int(slot,16) for slot in catalog} != SHOP_SLOTS:
        raise ValueError('Shop slot coverage differs')
    for key, text in catalog.items():
        slot = int(key,16)
        target = encoded_text(text,'ascii')+b'\0'
        pointer = old.word(slot)
        original = cstring(old,pointer)
        owners = [row['sites'] for row in refs if pointer <= row['address'] < pointer+len(original)]
        if (source.word(slot) != pointer or (slot,2) not in old.relocs or owners != [[slot]]
                or len(target)>len(original) or native_controls(target[:-1])!=native_controls(original[:-1])):
            raise ValueError('Unproven Shop text span: ' + key)
        offset = old.file_offset(pointer,len(original))
        value = target.ljust(len(original),b'\0')
        data[offset:offset+len(original)] = value
        edits.append((pointer,value))
    hook, payload, hook_size = add_hook(old,data)
    result = bytes(data)
    for base in (0x08804000,0x08900000,0x08fff000):
        prior, _, _, _ = section_load(raw,base)
        future, _, _, _ = section_load(result,base)
        struct.pack_into('<II',prior[0],HOOK,j(base+hook),0)
        for pointer,value in edits:
            prior[0][pointer:pointer+len(value)] = value
        if prior[:2]!=future[:2] or prior[2]!=future[2][:len(prior[2])]:
            raise ValueError('Other loaded bytes changed')
    skill = before['skill_subtitles']
    start = skill['table_file_offset']
    end = start + skill['table_bytes']
    if result[start:end]!=raw[start:end]:
        raise ValueError('Inherited on-demand skill caption bytes changed')
    report = copy.deepcopy(before)
    report.update(version=VERSION,input_version='0.1.67',input_sha256=sha(raw),
                  output_sha256=sha(result),output_elf_sha256=sha(result),elf_bytes=len(result),
                  payload_bytes=len(payload),module_growth_bytes=len(payload),
                  font_native_tail_loaded_extension_bytes=len(payload),
                  font_native_tail_loaded_extension_sha256=sha(payload),
                  total_relocations=len(old.relocs)+2,added_relocations=len(old.relocs)+2-71807,
                  runtime_verified=False)
    report['notice_allocation_guard'] = enforce(result, report)
    report['field_shop_068'] = dict(hook=HOOK,helper_rva=hook,helper_bytes=hook_size,
                                    module_page_growth=0,shop_slots=catalog)
    return result, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    options = parser.parse_args()
    catalog = json.loads(CATALOG.read_bytes())
    manifest = json.loads((BASE/'manifest.en.json').read_bytes())
    candidate, report = executable(catalog['shop'],manifest['setup_patch'])
    base_archive = BASE/'HP.CPK'
    field, banners = events(catalog['notices'],base_archive)
    voices, voice_report = voice_list(catalog['voice_names'],base_archive)
    scope = report['field_shop_068']
    scope.update(notices=banners,voice_resources=voice_report,catalog_sha256=sha(CATALOG.read_bytes()))
    print(json.dumps(dict(version=VERSION, categories=Counter(v['category'] for v in banners),
                          voice_entries=sum(v['entries'] for v in voice_report),shop=len(catalog['shop']),
                          assets=len(field)+len(voices),helper_bytes=scope['helper_bytes']),indent=2))
    if not options.write:
        return
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'EBOOT.BIN').write_bytes(candidate)
    (OUT/'executable.en.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    arguments = [sys.argv[0],'--archive',str(base_archive),'--version',VERSION,
                 '--expected-sha256',manifest['dialogue_cpk_sha256'],'--output',str(OUT/'HP.CPK'),'--write']
    for name, raw in {**field, **voices}.items():
        asset = OUT/'assets'/name
        asset.parent.mkdir(parents=True,exist_ok=True)
        asset.write_bytes(raw)
        arguments += ['--replace',f'{name}={asset}']
    with patch.object(sys,'argv',arguments):
        append_archive()


if __name__=='__main__':
    main()
