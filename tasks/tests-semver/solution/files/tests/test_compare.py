import unittest

from semverlite import compare, parse


class TestPrecedence(unittest.TestCase):
    def assertOrdered(self, versions):
        for i, a in enumerate(versions):
            for j, b in enumerate(versions):
                expected = (i > j) - (i < j)
                self.assertEqual(compare(a, b), expected, (a, b))

    def test_core(self):
        self.assertOrdered(["0.9.9", "1.0.0", "1.0.1", "1.1.0", "1.10.0", "2.0.0"])

    def test_spec_example(self):
        self.assertOrdered(["1.0.0-alpha", "1.0.0-alpha.1", "1.0.0-alpha.beta", "1.0.0-beta",
                            "1.0.0-beta.2", "1.0.0-beta.11", "1.0.0-rc.1", "1.0.0"])

    def test_numeric_below_alphanumeric(self):
        self.assertEqual(compare("1.0.0-1", "1.0.0-a"), -1)
        self.assertEqual(compare("1.0.0-alpha.9", "1.0.0-alpha.10"), -1)

    def test_build_metadata_ignored(self):
        self.assertEqual(compare("1.0.0+a", "1.0.0+b"), 0)
        self.assertEqual(compare("1.0.0-rc.1+x", "1.0.0-rc.1"), 0)

    def test_invalid(self):
        for bad in ["1", "1.0", "01.0.0", "1.0.0-", "1.0.0-01", "v1.0.0", ""]:
            with self.assertRaises(ValueError, msg=bad):
                parse(bad)


if __name__ == "__main__":
    unittest.main()
