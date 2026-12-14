"""Fitting a program to where the board really is: a plane transform from points as they were
taught to the same points as they are found now.

    t = {"a": [[a11, a12], [a21, a22]], "b": [bx, by]}      found = a * taught + b

One pair gives a shift; two give a shift, a turn and a scale; three or more that do not lie on
one line give the whole linear map (least squares when there are more than three).
"""
import math


def _similar(src, dst):
    n = len(src)
    cx, cy = sum(p[0] for p in src) / n, sum(p[1] for p in src) / n
    gx, gy = sum(p[0] for p in dst) / n, sum(p[1] for p in dst) / n
    spread = sum((x - cx) ** 2 + (y - cy) ** 2 for x, y in src)
    if spread < 1e-9:                                   # one point, or all in one place: a shift
        a, b = 1.0, 0.0
    else:
        a = sum((x - cx) * (X - gx) + (y - cy) * (Y - gy) for (x, y), (X, Y) in zip(src, dst)) / spread
        b = sum((x - cx) * (Y - gy) - (y - cy) * (X - gx) for (x, y), (X, Y) in zip(src, dst)) / spread
    return {"a": [[a, -b], [b, a]], "b": [gx - a * cx + b * cy, gy - b * cx - a * cy]}


def _linear(src, dst):
    """The whole linear map by least squares, or None when the points lie on one line."""
    n = len(src)
    cx, cy = sum(p[0] for p in src) / n, sum(p[1] for p in src) / n
    sxx = sum((x - cx) ** 2 for x, _ in src)
    syy = sum((y - cy) ** 2 for _, y in src)
    sxy = sum((x - cx) * (y - cy) for x, y in src)
    det = sxx * syy - sxy * sxy
    if det < 1e-6 * (sxx + syy) ** 2:
        return None
    rows, shift = [], []
    for k in (0, 1):
        g = sum(p[k] for p in dst) / n
        px = sum((x - cx) * (q[k] - g) for (x, _), q in zip(src, dst))
        py = sum((y - cy) * (q[k] - g) for (_, y), q in zip(src, dst))
        row = [(px * syy - py * sxy) / det, (py * sxx - px * sxy) / det]
        rows.append(row)
        shift.append(g - row[0] * cx - row[1] * cy)
    return {"a": rows, "b": shift}


def transform(src, dst):
    """The map that takes the points of src to those of dst, [(x, y), ...] each."""
    return (len(src) >= 3 and _linear(src, dst)) or _similar(src, dst)


def apply(t, x, y):
    (a, b), (c, d) = t["a"]
    return a * x + b * y + t["b"][0], c * x + d * y + t["b"][1]


def inverse(t):
    (a, b), (c, d) = t["a"]
    det = a * d - b * c
    ia = [[d / det, -b / det], [-c / det, a / det]]
    return {"a": ia, "b": [-(ia[0][0] * t["b"][0] + ia[0][1] * t["b"][1]), -(ia[1][0] * t["b"][0] + ia[1][1] * t["b"][1])]}


def turn(t):
    """By how many degrees the map turns things."""
    return math.degrees(math.atan2(t["a"][1][0] - t["a"][0][1], t["a"][0][0] + t["a"][1][1]))


def scale(t):
    (a, b), (c, d) = t["a"]
    return math.sqrt(abs(a * d - b * c))


def solve(m, v):
    """x of m * x = v for a 2 x 2 m; None when m cannot be turned over."""
    (a, b), (c, d) = m
    det = a * d - b * c
    if abs(det) < 1e-12:
        return None
    return (v[0] * d - b * v[1]) / det, (a * v[1] - v[0] * c) / det
