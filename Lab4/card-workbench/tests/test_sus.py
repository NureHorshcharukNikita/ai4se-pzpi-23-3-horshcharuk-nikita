"""Обчислення System Usability Scale."""

import pytest

from eval.sus import sus_score


def test_sus_score():
    assert sus_score([4, 2] * 5) == 75.0
    assert sus_score([5, 1] * 5) == 100.0
    assert sus_score([1, 5] * 5) == 0.0
    with pytest.raises(ValueError):
        sus_score([3] * 9)
