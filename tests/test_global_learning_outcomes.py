from datetime import date
import pytest

from global_learning.verify_outcomes import classify_direction


def test_outcome_direction_uses_reference_close_and_flat_band():
    assert classify_direction(100, 101) == "UP"
    assert classify_direction(100, 99) == "DOWN"
    assert classify_direction(100, 100.05) == "FLAT"


def test_outcome_direction_rejects_invalid_prices_and_band():
    with pytest.raises(ValueError):
        classify_direction(0, 100)
    with pytest.raises(ValueError):
        classify_direction(100, 100, 1.0)
