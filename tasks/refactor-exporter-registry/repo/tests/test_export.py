import unittest

from reports.export import export

ROWS = [{"name": "a, b", "n": 1}, {"name": "c", "n": 2.5, "x": None}]


class TestExport(unittest.TestCase):
    def test_csv(self):
        self.assertEqual(export(ROWS, "csv"), 'name,n,x\n"a, b",1,\nc,2.50,\n')

    def test_markdown(self):
        self.assertTrue(export(ROWS, "markdown").startswith("| name | n | x |"))

    def test_unknown(self):
        with self.assertRaises(ValueError):
            export(ROWS, "xml")


if __name__ == "__main__":
    unittest.main()
