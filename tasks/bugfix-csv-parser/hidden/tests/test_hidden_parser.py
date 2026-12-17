import csv
import io
import unittest

from minicsv import parse

CASES = [
    'a,"say ""hi""",c',
    'x,y,\n',
    'x,y,',
    'a,b\r\nc,d\r\n',
    '"multi\nline",2\n3,4\n',
    '"crlf\r\ninside",x\r\n',
    'a\n\nb\n',
    '\n',
    '""\n',
    '"",""\n',
    ',\n',
    ',,\n',
    'a"b,c\n',
    '"a""",b\n',
    '""""\n',
    'one\n',
    'p,"q,r",s\r\nt,u,v',
    '"x"\r\n"y"\r\n',
    'last,\r\n',
]


def reference(text):
    return [row for row in csv.reader(io.StringIO(text, newline=""), strict=True)]


class TestAgainstStdlib(unittest.TestCase):
    def test_cases(self):
        for text in CASES:
            with self.subTest(text=text):
                self.assertEqual(parse(text), reference(text))

    def test_reported_examples(self):
        self.assertEqual(parse('a,"say ""hi""",c'), [["a", 'say "hi"', "c"]])
        self.assertEqual(parse("x,y,\n"), [["x", "y", ""]])
        self.assertEqual(parse("a,b\r\nc,d\r\n"), [["a", "b"], ["c", "d"]])

    def test_empty_input(self):
        self.assertEqual(parse(""), [])

    def test_unterminated_after_escaped_quote(self):
        with self.assertRaises(ValueError):
            parse('"abc""')
        with self.assertRaises(ValueError):
            parse('a,"b\nc')


if __name__ == "__main__":
    unittest.main()
