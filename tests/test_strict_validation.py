"""The strict validation may use an outcome only when it had happened by the date being tested."""
import numpy as np

from src.strict_validation import known_mask


def test_known_mask_counts_only_finished_weeks():
    origins = np.array([10, 14, 18])
    # tested on week 18: a forecast made at week 10 has all of weeks 11 to 18 behind it, 12 weeks ahead reaches week 22
    m = known_mask(origins, 12, 18)
    assert m[0, :8].all() and not m[0, 8:].any()       # horizons 1 to 8 finished by week 18
    assert m[1, :4].all() and not m[1, 4:].any()       # origin 14: horizons 1 to 4
    assert not m[2].any()                              # origin 18: nothing finished yet
