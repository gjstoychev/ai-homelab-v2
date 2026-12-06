import unittest

from shop.export import to_csv


class ExportTest(unittest.TestCase):
    def test_csv(self):
        self.assertEqual(to_csv({"b": [(1, "1")], "a": [(2, "2.5")]}), "name,total\na,5.00\nb,1.00\n")
