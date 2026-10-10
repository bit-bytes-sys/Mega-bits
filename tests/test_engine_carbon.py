"""Tests for engine/carbon.py carbon savings module.

Uses small fake factors files created inside the test suite.
Compatible with pytest and python -m unittest.
"""

import math
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pytest

from engine.carbon import carbon_saving_kg, load_emission_factors


def test_mixed_and_zero_savings_with_fake_factors_file(tmp_path):
    """Test mixed savings and zero savings with a fake factors file."""
    fake_csv = tmp_path / "fake_emission_factors.csv"
    fake_csv.write_text(
        "fuel,kg_co2e_per_kwh,source,year\n"
        "electricity,0.25,Fake test source,2026\n"
        "gas,0.20,Fake test source,2026\n",
        encoding="utf-8",
    )

    # 1. Mixed result: positive gas saving with negative electricity saving
    # elec_saving_kwh = -1000, gas_saving_kwh = 3000
    # expected = (-1000 * 0.25) + (3000 * 0.20) = -250 + 600 = 350.0
    mixed_result = carbon_saving_kg(
        elec_saving_kwh=-1000.0,
        gas_saving_kwh=3000.0,
        factors_path=fake_csv,
    )
    assert math.isclose(mixed_result, 350.0, rel_tol=1e-9)

    # 2. Zero savings gives zero
    zero_result = carbon_saving_kg(
        elec_saving_kwh=0.0,
        gas_saving_kwh=0.0,
        factors_path=fake_csv,
    )
    assert zero_result == 0.0

    # 3. Positive savings on both fuels
    # elec_saving_kwh = 400, gas_saving_kwh = 500
    # expected = (400 * 0.25) + (500 * 0.20) = 100 + 100 = 200.0
    pos_result = carbon_saving_kg(
        elec_saving_kwh=400.0,
        gas_saving_kwh=500.0,
        factors_path=fake_csv,
    )
    assert math.isclose(pos_result, 200.0, rel_tol=1e-9)


def test_missing_factors_file_raises_error():
    """Missing file must raise FileNotFoundError."""
    non_existent = Path("non_existent_dir/no_factors.csv")
    with pytest.raises(FileNotFoundError):
        carbon_saving_kg(100.0, 100.0, factors_path=non_existent)


def test_missing_fuel_factor_raises_error(tmp_path):
    """Missing fuel row (e.g. gas missing) must raise ValueError."""
    incomplete_csv = tmp_path / "incomplete_factors.csv"
    incomplete_csv.write_text(
        "fuel,kg_co2e_per_kwh,source,year\n"
        "electricity,0.25,Fake test source,2026\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError) as excinfo:
        carbon_saving_kg(100.0, 100.0, factors_path=incomplete_csv)
    assert "Missing required emission factor" in str(excinfo.value)


def test_invalid_numeric_factor_raises_error(tmp_path):
    """Non-numeric factor value must raise ValueError."""
    invalid_csv = tmp_path / "invalid_factors.csv"
    invalid_csv.write_text(
        "fuel,kg_co2e_per_kwh,source,year\n"
        "electricity,not_a_number,Fake test source,2026\n"
        "gas,0.20,Fake test source,2026\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError) as excinfo:
        carbon_saving_kg(100.0, 100.0, factors_path=invalid_csv)
    assert "Invalid numeric emission factor" in str(excinfo.value)


def test_default_file_loads_and_zeros():
    """Default factors file loads properly and zero savings return 0.0."""
    result = carbon_saving_kg(0.0, 0.0)
    assert result == 0.0


class TestEngineCarbon(unittest.TestCase):
    """Unittest compatibility wrapper."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.fake_csv = Path(self.temp_dir.name) / "fake_factors.csv"
        self.fake_csv.write_text(
            "fuel,kg_co2e_per_kwh,source,year\n"
            "electricity,0.25,Fake test source,2026\n"
            "gas,0.20,Fake test source,2026\n",
            encoding="utf-8",
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_mixed_and_zero_savings(self):
        mixed = carbon_saving_kg(-1000.0, 3000.0, factors_path=self.fake_csv)
        self.assertAlmostEqual(mixed, 350.0)

        zero = carbon_saving_kg(0.0, 0.0, factors_path=self.fake_csv)
        self.assertEqual(zero, 0.0)

    def test_missing_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            carbon_saving_kg(100.0, 100.0, factors_path=Path("does_not_exist.csv"))


if __name__ == "__main__":
    unittest.main()
