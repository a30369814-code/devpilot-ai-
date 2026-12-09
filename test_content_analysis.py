import unittest
from analyzer import analyze_content


class ContentAnalysisTests(unittest.TestCase):
    def test_order_and_filename(self):
        self.assertEqual(analyze_content('src/example.py', 'x  \n\ty'), [
            {'file': 'src/example.py', 'line': 1, 'rule': 'trailing-whitespace'},
            {'file': 'src/example.py', 'line': 2, 'rule': 'python-tab'},
            {'file': 'src/example.py', 'line': 2, 'rule': 'missing-final-newline'},
        ])

    def test_rule_selection_and_empty_content(self):
        self.assertEqual(analyze_content('x.py', 'x  ', rules=[]), [])
        self.assertEqual(analyze_content('x.py', ''), [])
        with self.assertRaises(ValueError):
            analyze_content('x.py', '', rules=['unknown'])

    def test_non_python_tabs(self):
        self.assertEqual(analyze_content('x.js', '\tx\n'), [])

    def test_uppercase_python_extension(self):
        self.assertEqual(analyze_content('x.PY', '\tx\n'), [
            {'file': 'x.PY', 'line': 1, 'rule': 'python-tab'},
        ])

    def test_line_endings_match_local_text_reads(self):
        expected = analyze_content('x.py', 'x  \n\ty\n')
        for ending in ('\r\n', '\r'):
            with self.subTest(ending=ending):
                self.assertEqual(analyze_content('x.py', 'x  '+ending+'\ty'+ending), expected)
