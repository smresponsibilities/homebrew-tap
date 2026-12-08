import unittest
from promote_distribution import plan, stable


class PromotionTests(unittest.TestCase):
    def test_update(self):
        self.assertTrue(plan("0.4.3", "0.4.10", False))

    def test_duplicate(self):
        self.assertFalse(plan("0.4.4", "0.4.4", True))

    def test_same_version_mutation(self):
        with self.assertRaises(ValueError):
            plan("0.4.4", "0.4.4", False)

    def test_rollback(self):
        with self.assertRaises(ValueError):
            plan("0.4.10", "0.4.4", False)

    def test_invalid_versions(self):
        for version in ("v0.4.4", "0.4.4-rc1", "0.04.4", "../../x"):
            with self.assertRaises(ValueError):
                stable(version)


if __name__ == "__main__":
    unittest.main()
