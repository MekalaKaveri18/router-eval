import unittest

from minicsv import parse


class TestParse(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(parse("a,b,c\n1,2,3\n"), [["a", "b", "c"], ["1", "2", "3"]])

    def test_quoted_comma(self):
        self.assertEqual(parse('"a,b",c'), [["a,b", "c"]])

    def test_no_trailing_newline(self):
        self.assertEqual(parse("a,b"), [["a", "b"]])

    def test_unterminated(self):
        with self.assertRaises(ValueError):
            parse('"abc')


if __name__ == "__main__":
    unittest.main()
