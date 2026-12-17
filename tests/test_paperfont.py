import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'paperfont'))
import train
from form import PAGES
from gfont_io import encode_entry, decode_entry


class PaperFontTests(unittest.TestCase):
    def test_pf01_split(self):
        self.assertEqual(len(set(''.join(PAGES))), 200)
        for seq in [PAGES[0], PAGES[1], ''.join(PAGES)]:
            training, held = train.split_samples(seq)
            self.assertEqual((training, held), train.split_samples(reversed(seq)))
            self.assertFalse(set(training) & set(held))
            self.assertEqual(set(training + held), set(seq))
            self.assertEqual(len(held), 19)

    def test_missing_paper(self):
        with self.assertRaises(ValueError):
            train.split_samples([])

    def test_pen_up_and_dot(self):
        paths = [[(1.5, -3), (4, 7)], [(2, 4)]]
        raw = encode_entry(20013, paths)
        self.assertEqual(decode_entry(raw), paths)
        with self.assertRaises(ValueError):
            decode_entry(raw[:-1])

    def test_charset(self):
        self.assertEqual(len(set(train.all_chars())), 6763)
