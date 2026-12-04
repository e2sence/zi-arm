"""Kinematics of the station arm. Pure functions, no hardware.

Frame: origin on the table under the J1 axis, X along the straight arm, Y sideways, Z up, mm.
Angles in degrees. Joints:
    q1 shoulder, q2 elbow        vertical axes, links L1 and L2
    q3 head turn                 vertical axis at the end of link 2
    q4 lift                      parallelogram with bars of length lift_bar; 0 = bars level,
                                 positive lifts. The phone stays level; the lens moves on an arc,
                                 so lifting also changes how far the lens is ahead of the J3 axis.
A pose is (x, y, z, yaw): the point of the table under the lens, the lens height over the table
and the turn of the frame about the vertical (0 = frame square to the table's X axis).
"""
import math


class KinError(Exception):
    pass


def wrap(deg):
    return (deg + 180.0) % 360.0 - 180.0


def _ahead(g, q4):
    return g["lift_bar"] * math.cos(math.radians(q4)) + g["lens_ahead"]


def fk(q, g):
    """Joint angles -> (x, y, z, yaw)."""
    r1, r12 = math.radians(q[0]), math.radians(q[0] + q[1])
    yaw = q[0] + q[1] + q[2]
    psi = math.radians(yaw)
    ahead = _ahead(g, q[3])
    return (g["L1"] * math.cos(r1) + g["L2"] * math.cos(r12) + ahead * math.cos(psi),
            g["L1"] * math.sin(r1) + g["L2"] * math.sin(r12) + ahead * math.sin(psi),
            g["lens_height"] + g["lift_bar"] * math.sin(math.radians(q[3])),
            wrap(yaw))


def z_range(g, lo, hi):
    """Lens heights reachable with the lift between lo and hi degrees."""
    return (g["lens_height"] + g["lift_bar"] * math.sin(math.radians(lo)),
            g["lens_height"] + g["lift_bar"] * math.sin(math.radians(hi)))


def ik(x, y, z, yaw, g, limits=None):
    """Pose -> [q1, q2, q3, q4]. limits: [(min, max)] per joint, checked if given.
    Raises KinError with the reason when the pose cannot be reached."""
    s = (z - g["lens_height"]) / g["lift_bar"]
    if abs(s) > 1.0:
        raise KinError("height %.0f mm is beyond the lift" % z)
    q4 = math.degrees(math.asin(s))
    psi = math.radians(yaw)
    ahead = _ahead(g, q4)
    tx, ty = x - ahead * math.cos(psi), y - ahead * math.sin(psi)      # the J3 axis
    L1, L2 = g["L1"], g["L2"]
    d2 = tx * tx + ty * ty
    c = (d2 - L1 * L1 - L2 * L2) / (2 * L1 * L2)
    if c > 1.0:
        raise KinError("point (%.0f, %.0f) is too far: %.0f mm beyond full reach"
                       % (x, y, math.sqrt(d2) - (L1 + L2)))
    if c < -1.0:
        raise KinError("point (%.0f, %.0f) is too close to the J1 axis" % (x, y))
    q2 = g.get("elbow", -1) * math.degrees(math.acos(c))
    r2 = math.radians(q2)
    q1 = math.degrees(math.atan2(ty, tx) - math.atan2(L2 * math.sin(r2), L1 + L2 * math.cos(r2)))
    q = [wrap(q1), q2, wrap(yaw - q1 - q2), q4]
    if limits:
        for i, (lo, hi) in enumerate(limits):
            if not lo - 1e-6 <= q[i] <= hi + 1e-6:
                raise KinError("J%d would be at %.1f°, outside its limits %g..%g" % (i + 1, q[i], lo, hi))
    return q
