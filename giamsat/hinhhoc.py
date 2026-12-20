"""Các phép hình học đơn giản trên toạ độ chuẩn hoá (0..1)."""


def point_in_polygon(x, y, poly):
    """Ray casting: True nếu điểm (x, y) nằm trong đa giác poly = [[x, y], ...]."""
    inside = False
    n = len(poly)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > y) != (yj > y):
            x_cross = (xj - xi) * (y - yi) / (yj - yi) + xi
            if x < x_cross:
                inside = not inside
        j = i
    return inside


def _cross(ax, ay, bx, by, px, py):
    """Dấu của tích có hướng: >0 nếu P nằm bên trái vectơ A->B."""
    return (bx - ax) * (py - ay) - (by - ay) * (px - ax)


def segments_intersect(p1, p2, q1, q2):
    d1 = _cross(*q1, *q2, *p1)
    d2 = _cross(*q1, *q2, *p2)
    d3 = _cross(*p1, *p2, *q1)
    d4 = _cross(*p1, *p2, *q2)
    return (d1 * d2 < 0) and (d3 * d4 < 0)


def crossing_direction(prev, cur, line):
    """Xe đi từ prev -> cur có cắt vạch line = [A, B] không.

    Trả về "vao" nếu đi cùng chiều mũi tên của vạch (mũi tên chỉ sang
    bên phải của vectơ A->B trên ảnh), "ra" nếu ngược lại, None nếu không cắt.
    """
    a, b = line
    if not segments_intersect(prev, cur, a, b):
        return None
    side_prev = _cross(*a, *b, *prev)
    # Trên ảnh trục y hướng xuống, nên "bên phải" của A->B có tích có hướng > 0.
    return "vao" if side_prev < 0 else "ra"
