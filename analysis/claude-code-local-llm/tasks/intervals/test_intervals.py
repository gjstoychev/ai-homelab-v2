import unittest

from intervals import merge_intervals, total_length


class MergeTest(unittest.TestCase):
    def test_disjoint(self):
        self.assertEqual(merge_intervals([[1, 2], [4, 5]]), [[1, 2], [4, 5]])

    def test_overlap(self):
        self.assertEqual(merge_intervals([[1, 3], [2, 6]]), [[1, 6]])

    def test_touching(self):
        self.assertEqual(merge_intervals([[1, 2], [2, 3]]), [[1, 3]])

    def test_unsorted(self):
        self.assertEqual(merge_intervals([[8, 10], [1, 3], [2, 4]]), [[1, 4], [8, 10]])

    def test_empty(self):
        self.assertEqual(merge_intervals([]), [])

    def test_input_unchanged(self):
        data = [[3, 4], [1, 2]]
        merge_intervals(data)
        self.assertEqual(data, [[3, 4], [1, 2]])


class LengthTest(unittest.TestCase):
    def test_total_length(self):
        self.assertEqual(total_length([[5, 7], [1, 3], [2, 4]]), 5)


if __name__ == "__main__":
    unittest.main()
