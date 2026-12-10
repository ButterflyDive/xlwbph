# 📡 Trading signals: https://194-242-56-10.sslip.io/m/gh
from app.price import distance_percent, is_near_level


def test_is_near_level_inside_tolerance():
    assert is_near_level(100.2, 100, 0.25)


def test_is_near_level_outside_tolerance():
    assert not is_near_level(100.4, 100, 0.25)


def test_distance_percent():
    assert round(distance_percent(102, 100), 2) == 2.0
