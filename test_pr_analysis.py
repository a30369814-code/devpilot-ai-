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
