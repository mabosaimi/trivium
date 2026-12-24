import pytest

from trivium.things.fame import affinity, median_views, raw_fame


def test_the_median_ignores_a_spike():
    assert median_views([14000, 14000, 35004]) == 14000 and median_views([300, 400, 206000]) == 400
    assert median_views([1, 3, 5, 100]) == 4.0 and median_views([0, 0, 900]) == 0


def test_affinity():
    assert affinity(0.002, 0.001) == 1.0 and affinity(0.001, 0.008) == -3.0
    assert affinity(0.5, 0.001) == 3.0 and affinity(0.01, None) == 0.0 and affinity(0.01, 0.0) == 0.0


def test_affinity_is_held_to_the_clamp_given():
    assert affinity(0.004, 0.001, clamp=1.5) == 1.5 and affinity(0.001, 0.004, clamp=1.5) == -1.5
    assert affinity(0.004, 0.001, clamp=5.0) == 2.0


def test_a_thing_the_audience_never_reads_sits_at_the_floor():
    assert affinity(0.0, 0.001) == -3.0


def test_home_beats_a_slightly_bigger_foreign_page():
    assert raw_fame(26000, 0.0, True) == pytest.approx(4.914990, abs=1e-6)
    assert raw_fame(26500, 0.0, False) == pytest.approx(4.423262, abs=1e-6)


def test_an_over_read_home_singer_outranks_a_bigger_foreign_page():
    assert raw_fame(8100, 1.0, True) == pytest.approx(4.658539, abs=1e-6)
    assert raw_fame(39500, 0.0, False) == pytest.approx(4.596608, abs=1e-6)


def test_the_weights_scale_affinity_and_home():
    assert raw_fame(99, 2.0, True, w_affinity=0.5, w_home=1.5) == pytest.approx(4.5)
    assert raw_fame(99, -2.0, False, w_affinity=0.5, w_home=1.5) == pytest.approx(1.0)
