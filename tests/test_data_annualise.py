import unittest
from data.annualise import annualise


class TestDataAnnualise(unittest.TestCase):
    def test_twelve_months_gives_plain_sum(self):
        # 12 months gives the plain sum
        monthly = [120.0, 110.0, 95.0, 80.0, 70.0, 60.0, 50.0, 55.0, 65.0, 85.0, 105.0, 130.0]
        expected_sum = sum(monthly)
        result = annualise(monthly)
        self.assertAlmostEqual(result, expected_sum, places=5)

    def test_eleven_months_of_100_gives_1200(self):
        # 11 months of 100 each gives 1200
        monthly = [100.0] * 11
        result = annualise(monthly)
        self.assertEqual(result, 1200.0)

    def test_nine_months_works(self):
        # 9 months works and returns the scaled 12-month value
        monthly = [100.0] * 9
        result = annualise(monthly)
        self.assertIsNotNone(result)
        self.assertEqual(result, 1200.0)

    def test_eight_months_gives_none(self):
        # 8 months gives None
        monthly = [100.0] * 8
        result = annualise(monthly)
        self.assertIsNone(result)

    def test_missing_month_never_treated_as_zero(self):
        # A missing month is never treated as zero
        # 11 months of 100 with 1 None should equal 1200 (omitting the missing month)
        # If the missing month were treated as 0, (1100 / 12) * 12 would incorrectly equal 1100
        monthly_with_none = [100.0] * 11 + [None]
        result = annualise(monthly_with_none)
        self.assertEqual(result, 1200.0)

        # 8 present months with 1 None should still return None, not be counted as 9
        eight_with_none = [100.0] * 8 + [None]
        self.assertIsNone(annualise(eight_with_none))


if __name__ == "__main__":
    unittest.main()
