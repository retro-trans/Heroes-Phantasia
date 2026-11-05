"""Regression against both shipped multi-line remaps and the actual ELF table."""
import copy
import json
import unittest
from executable_text_patch import Elf
from notice_allocation_guard import enforce
from prepare_adloaz_062 import BASE, build


class NoticeAllocationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = (BASE / 'EBOOT.BIN').read_bytes()
        cls.old_report = json.loads((BASE / 'manifest.en.json').read_text())['setup_patch']
        cls.fixed, cls.report = build()

    def test_shipped_crash_and_later_join_notice_are_rejected(self):
        with self.assertRaisesRegex(ValueError, 'field_notice_047_07.*field_notice_061_party_unlock'):
            enforce(self.old, self.old_report)

    def test_every_installed_notice_preserves_native_allocation(self):
        result = enforce(self.fixed, self.report)
        self.assertEqual((result['notices'], result['event_occurrences']), (14, 17))
        discovery = next(r for r in result['rows'] if r['id'].endswith('discovery'))
        self.assertEqual((discovery['source_rows'], discovery['target_rows']), (2, 2))

    def test_either_old_payload_is_independently_rejected(self):
        for patch in self.report['notice_allocation_062']['patches']:
            with self.subTest(notice=patch['id']):
                data = bytearray(self.fixed); start = patch['file_offset']; end = start + patch['old_bytes']
                data[start:end] = self.old[start:end]
                report = copy.deepcopy(self.report)
                report['field_labels_047']['notices'] = [
                    next(r for r in self.old_report['field_labels_047']['notices'] if r['id'] == row['id'])
                    if row['id'] == patch['id'] else row for row in report['field_labels_047']['notices']]
                with self.assertRaisesRegex(ValueError, patch['id']):
                    enforce(bytes(data), report)

    def test_missing_metadata_and_wrong_installed_table_are_rejected(self):
        with self.assertRaises(ValueError):
            enforce(self.fixed, {})
        data = bytearray(self.fixed)
        at = Elf(data).file_offset(self.report['database_notice_061']['table_rva'], 4)
        data[at] ^= 1
        with self.assertRaisesRegex(ValueError, 'pointer table'):
            enforce(bytes(data), self.report)


if __name__ == '__main__':
    unittest.main()
