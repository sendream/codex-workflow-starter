import unittest

from labels import clean_labels


class OneShotLabels:
    def __init__(self, values):
        self._values = list(values)
        self._iterated = False

    def __iter__(self):
        if self._iterated:
            raise AssertionError("the iterable was consumed more than once")
        self._iterated = True
        return iter(self._values)


class CleanLabelsVisibleTests(unittest.TestCase):
    def test_preserves_first_seen_order(self):
        self.assertEqual(clean_labels([" zebra ", "Alpha", "beta"]), ["zebra", "Alpha", "beta"])

    def test_preserves_first_spelling_when_deduplicating(self):
        self.assertEqual(clean_labels([" Release ", "release", "RELEASE"]), ["Release"])

    def test_accepts_a_one_shot_iterable(self):
        values = OneShotLabels([" One ", "ONE", "", "Two"])
        self.assertEqual(clean_labels(values), ["One", "Two"])


if __name__ == "__main__":
    unittest.main()
