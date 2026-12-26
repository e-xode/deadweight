import unittest


class Trial(unittest.TestCase):
    def test_that_fails_on_purpose(self):
        self.fail("trial of the branch rules")
