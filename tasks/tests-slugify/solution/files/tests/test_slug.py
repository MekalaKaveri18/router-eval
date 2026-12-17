import unittest

from textutil import slugify


class TestSlugify(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(slugify("Hello, World!"), "hello-world")

    def test_accents(self):
        self.assertEqual(slugify("Caf\u00e9 cr\u00e8me"), "cafe-creme")

    def test_non_ascii_dropped(self):
        self.assertEqual(slugify("\u65e5\u672c abc"), "abc")

    def test_runs_collapse_and_strip(self):
        self.assertEqual(slugify("  --a  b__c--  "), "a-b-c")

    def test_custom_sep(self):
        self.assertEqual(slugify("a b", sep="_"), "a_b")

    def test_empty(self):
        self.assertEqual(slugify("!!!"), "")

    def test_max_len_word_boundary(self):
        self.assertEqual(slugify("hello big world", max_len=9), "hello-big")
        self.assertEqual(slugify("hello big world", max_len=8), "hello")
        self.assertEqual(slugify("hello big world", max_len=6), "hello")

    def test_max_len_long_first_word(self):
        self.assertEqual(slugify("abcdefghij klm", max_len=4), "abcd")

    def test_max_len_not_needed(self):
        self.assertEqual(slugify("short", max_len=50), "short")


if __name__ == "__main__":
    unittest.main()
