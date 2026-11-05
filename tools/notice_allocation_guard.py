"""Reject late field-notice substitutions that change native row allocation.

The native owner counts rows before the parser-entry remap runs. Its row array
cannot grow when the replacement introduces a line/page separator.
"""
import hashlib
import struct
from pathlib import Path

from executable_text_patch import Elf, encoded_text
from native_menu_install_plan import cstring


def shape(payload):
    # These low control bytes cannot be Shift-JIS trail bytes. The reviewed
    # notices use ASCII numeric control arguments (style and player selector).
    return [value for value in payload if value in (0x0e, 0x10, 0x11, 0x12)]


def enforce(executable, report):
    data = executable if isinstance(executable, bytes) else Path(executable).read_bytes()
    elf = Elf(data)
    scope = report.get('field_labels_047', {})
    notices = scope.get('notices')
    table = report.get('database_notice_061', {}).get('table_rva')
    if not notices or not isinstance(table, int):
        raise ValueError('Field notice allocation guard requires installed remap metadata')
    expected = b''.join(struct.pack('<II', row['source_payload_rva'], row['target_payload_rva'])
                        for row in notices) + bytes(8)
    at = elf.file_offset(table, len(expected))
    if data[at:at + len(expected)] != expected:
        raise ValueError('Field notice pointer table differs from allocation audit')
    rows, failures = [], []
    for row in notices:
        source = cstring(elf, row['source_payload_rva'])
        target = cstring(elf, row['target_payload_rva'])
        if (len(source) != row['source_payload_bytes'] or
                hashlib.sha256(source).hexdigest() != row['source_payload_sha256'] or
                len(target) != row['target_payload_bytes'] or
                target != encoded_text(row['target'], 'ascii') + b'\0'):
            raise ValueError('Field notice payload differs: ' + row['id'])
        before, after = shape(source), shape(target)
        if before != after:
            failures.append(row['id'])
        rows.append(dict(id=row['id'], source_controls=before, target_controls=after,
                         source_rows=source.count(b'\x11') + 1,
                         target_rows=target.count(b'\x11') + 1,
                         occurrences=len(row['offsets'])))
    if failures:
        raise ValueError('Field notice exceeds original row/page allocation: ' + ', '.join(failures))
    return dict(guard_passed=True, notices=len(rows),
                event_occurrences=sum(row['occurrences'] for row in rows), rows=rows,
                rule='Preserve original line/page/end control sequence before late remap')
