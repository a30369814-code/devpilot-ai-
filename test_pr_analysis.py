import unittest

from analyzer import MAX_FILE_BYTES
from pr_analysis import analyze_pr_files


class PRAnalysisTests(unittest.TestCase):
    def test_renamed_file_uses_full_new_content(self):
        result = analyze_pr_files(
            [{'filename': 'new.PY', 'status': 'renamed'}],
            lambda name: b'\tprint(1)')
        self.assertEqual(result['files_scanned'], 1)
        self.assertEqual(result['scope'], 'whole-file')
        self.assertEqual({f['rule'] for f in result['findings']},
                         {'python-tab', 'missing-final-newline'})
        self.assertTrue(result['complete'])

    def test_skipped_paths_are_not_read(self):
        changes = [{'filename': name, 'status': status} for name, status in
                   [('old.py', 'removed'), ('node_modules/a.js', 'added'),
                    ('image.png', 'added'), ('../outside.py', 'added')]]
        result = analyze_pr_files(changes, lambda name: self.fail(name))
        self.assertEqual(result['files_scanned'], 0)
        self.assertEqual(result['skipped_files']['excluded'], 2)
        self.assertEqual(result['skipped_files']['removed'], 1)
        self.assertEqual(result['skipped_files']['unsupported_extension'], 1)

    def test_empty_change_list_is_complete(self):
        result = analyze_pr_files([], lambda name: self.fail(name))
        self.assertTrue(result['complete'])
        self.assertEqual(result['files_scanned'], 0)
        self.assertEqual(result['findings'], [])

    def test_truncated_enumeration_is_not_clean(self):
        result = analyze_pr_files([], lambda name: self.fail(name),
                                  enumeration_complete=False)
        self.assertFalse(result['complete'])
        self.assertFalse(result['enumeration_complete'])

    def test_partial_enumeration_preserves_findings(self):
        result = analyze_pr_files(
            [{'filename': 'a.py', 'status': 'modified'}],
            lambda name: b'print(1)', enumeration_complete=False)
        self.assertFalse(result['complete'])
        self.assertEqual(result['files_scanned'], 1)
        self.assertEqual([f['rule'] for f in result['findings']],
                         ['missing-final-newline'])

    def test_unavailable_file_does_not_hide_other_findings(self):
        def read(name):
            if name == 'missing.py':
                raise OSError('unavailable')
            return b'print(1)'
        result = analyze_pr_files(
            [{'filename': name, 'status': 'modified'}
             for name in ('missing.py', 'available.py')], read)
        self.assertFalse(result['complete'])
        self.assertEqual(result['files_scanned'], 1)
        self.assertEqual(result['skipped_files']['unavailable'], 1)
        self.assertEqual([f['rule'] for f in result['findings']],
                         ['missing-final-newline'])

    def test_unavailable_content_marks_partial(self):
        def read(name):
            raise OSError('unavailable')
        result = analyze_pr_files([{'filename': 'a.py', 'status': 'modified'}], read)
        self.assertFalse(result['complete'])
        self.assertEqual(result['skipped_files']['unavailable'], 1)

    def test_large_and_invalid_content_mark_partial(self):
        result = analyze_pr_files(
            [{'filename': name, 'status': 'added'} for name in ('a.py', 'b.py')],
            lambda name: b'x' * (MAX_FILE_BYTES + 1) if name == 'a.py' else b'\xff')
        self.assertFalse(result['complete'])
        self.assertEqual(result['skipped_files']['too_large'], 1)
        self.assertEqual(result['skipped_files']['undecodable'], 1)


if __name__ == '__main__':
    unittest.main()
