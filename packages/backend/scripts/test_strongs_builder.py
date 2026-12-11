import collections
import importlib.util
import io
import json
from pathlib import Path
import re
import unittest

spec = importlib.util.spec_from_file_location('builder', Path(__file__).with_name('build-strongs.py'))
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)
FIXTURES = Path(__file__).with_name('fixtures')


def parse(body):
    return builder.parse_osis(io.StringIO('<osis>' + body + '</osis>'))


def verse(body):
    return parse('<verse sID="Gen.1.1"/>' + body + '<verse eID="Gen.1.1"/>')['Gen.1.1']


class SourceTagsTest(unittest.TestCase):
    def test_explicit_phrase_boundaries_without_neighbor_expansion(self):
        spans = builder.project_spans('before a phrase after', verse('before <w lemma="strong:G0001 strong:G0002">a phrase</w> after'))
        self.assertEqual(spans, [['before ', 0], ['a phrase', ['G1', 'G2']], [' after', 0]])

    def test_supplied_words_inside_phrase_have_no_links(self):
        spans = builder.project_spans('did understand', verse('<w lemma="strong:G1"><transChange type="added">did</transChange> understand</w>'))
        self.assertEqual(spans, [['did', 0, 1], [' ', 0], ['understand', ['G1']]])

    def test_notes_and_titles_never_become_verse_words(self):
        segments = verse('<title>Heading</title><w lemma="strong:H1">Word<note>Not scripture</note></w>.')
        self.assertEqual(builder.project_spans('Word.', segments), [['Word', ['H1']], ['.', 0]])

    def test_punctuation_and_case_preserve_exact_server_text(self):
        segments = verse('<w lemma="strong:H1">the Lord</w>')
        spans = builder.project_spans('the LORD!', segments)
        self.assertEqual(spans, [['the LORD', ['H1']], ['!', 0]])

    def test_word_changes_and_truncated_verses_are_rejected(self):
        segments = verse('<w lemma="strong:H1">firstborn</w>')
        self.assertIsNone(builder.project_spans('first born', segments))
        self.assertIsNone(builder.project_spans('firstborn son', segments))
        self.assertIsNone(builder.project_spans('different', segments))

    def test_tags_do_not_cross_verse_boundaries(self):
        rows = parse('<verse sID="Gen.1.1"/>end<verse eID="Gen.1.1"/><verse sID="Gen.1.2"/><w lemma="strong:H1">start</w><verse eID="Gen.1.2"/>')
        self.assertEqual(builder.project_spans('end', rows['Gen.1.1']), [['end', 0]])
        self.assertEqual(builder.project_spans('start', rows['Gen.1.2']), [['start', ['H1']]])

    def test_raw_source_omissions_are_not_carried_to_following_verses(self):
        old = json.loads((FIXTURES / 'kaiserlik-genesis-1.json').read_text())
        new = builder.parse_osis(FIXTURES / 'crosswire-genesis-1.xml')
        old_codes = collections.Counter(re.findall(r'\[([GH]\d+)\]', ' '.join(old.values())))
        new_codes = collections.Counter(c for segments in new.values() for _, codes, _, _ in segments for c in codes)
        self.assertEqual(new_codes - old_codes, {'H776': 1, 'H4325': 1, 'H216': 1})
        self.assertEqual(old_codes - new_codes, {})
        self.assertFalse(old['Gen|1|2'].startswith('[H776]'))

    def test_genesis_endings_and_source_specific_created_group(self):
        rows = builder.parse_osis(FIXTURES / 'crosswire-genesis-1.xml')
        text = 'In the beginning God created the heaven and the earth.'
        spans = builder.project_spans(text, rows['Gen.1.1'])
        linked = {s[0]: s[1] for s in spans if s[1]}
        self.assertEqual(linked['the earth'], ['H776'])
        self.assertEqual(linked['In the beginning'], ['H7225'])
        self.assertEqual(linked['created'], ['H853', 'H1254'])
        self.assertIn(('of the waters', ('H4325',)), [(s[0], s[1]) for s in rows['Gen.1.2']])

    def test_unpaired_milestones_and_invalid_codes_fail(self):
        with self.assertRaises(ValueError):
            parse('<verse sID="Gen.1.1"/>text<verse eID="Gen.1.2"/>')
        with self.assertRaises(ValueError):
            verse('<w lemma="strong:Hbad">word</w>')

    def test_changed_source_checksum_fails(self):
        with self.assertRaisesRegex(ValueError, 'checksum'):
            builder.verified_source(FIXTURES / 'crosswire-genesis-1.xml')


if __name__ == '__main__':
    unittest.main()
