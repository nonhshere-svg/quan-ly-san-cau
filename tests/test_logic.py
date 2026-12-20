from datetime import datetime

from giamsat.hinhhoc import crossing_direction, point_in_polygon
from giamsat.phantich import in_schedule

SQUARE = [[0.2, 0.2], [0.8, 0.2], [0.8, 0.8], [0.2, 0.8]]
LINE = [[0.0, 0.5], [1.0, 0.5]]  # vạch ngang, mũi tên "vào" chỉ xuống dưới


def test_point_in_polygon():
    assert point_in_polygon(0.5, 0.5, SQUARE)
    assert not point_in_polygon(0.1, 0.5, SQUARE)
    assert not point_in_polygon(0.5, 0.9, SQUARE)


def test_crossing_down_is_in():
    assert crossing_direction((0.5, 0.4), (0.5, 0.6), LINE) == "vao"


def test_crossing_up_is_out():
    assert crossing_direction((0.5, 0.6), (0.5, 0.4), LINE) == "ra"


def test_no_crossing():
    assert crossing_direction((0.5, 0.1), (0.5, 0.4), LINE) is None
    # đi qua phần kéo dài, ngoài đoạn vạch
    assert crossing_direction((0.5, 0.4), (0.5, 0.6), [[0.6, 0.5], [0.9, 0.5]]) is None


def test_reversed_line_swaps_direction():
    rev = [LINE[1], LINE[0]]
    assert crossing_direction((0.5, 0.4), (0.5, 0.6), rev) == "ra"


def test_schedule():
    at = lambda h, m=0: datetime(2026, 1, 1, h, m)  # noqa: E731
    assert in_schedule({"from": "", "to": ""}, at(12))
    assert in_schedule({"from": "08:00", "to": "17:00"}, at(12))
    assert not in_schedule({"from": "08:00", "to": "17:00"}, at(18))
    night = {"from": "22:00", "to": "06:00"}
    assert in_schedule(night, at(23)) and in_schedule(night, at(3))
    assert not in_schedule(night, at(12))
