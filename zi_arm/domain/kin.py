"""Kinematics of the station arm.

Frame: origin on the table under the J1 axis, X along the straight arm, Y sideways, Z up, mm.
Angles in degrees. Joints:
    q1 shoulder, q2 elbow        vertical axes, links L1 and L2
    q3 head turn                 vertical axis at the end of link 2
    q4 lift                      parallelogram with bars of length lift_bar; 0 = bars level,
                                 positive lifts. The phone stays level; the lens moves on an arc,
                                 so lifting also changes how far the lens is ahead of the J3 axis.
A pose is (x, y, z, yaw): the point of the table under the lens, the lens height over the table
and the turn of the frame about the vertical (0 = frame square to the table's X axis).

Geometry g: {"L1", "L2", "lift_bar", "lens_ahead", "lens_height", "elbow"}; lens_ahead is the
lens's distance ahead of the bar's end, lens_height its height with the bars level.
"""
import math

from .errors import Refusal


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
            lens_z(g, q[3]),
            wrap(yaw))


def lens_z(g, lift):
    """Lens height with the lift at an angle."""
    return g["lens_height"] + g["lift_bar"] * math.sin(math.radians(lift))


def lift_for(g, z):
    """Lift angle that puts the lens at height z."""
    s = (z - g["lens_height"]) / g["lift_bar"]
    if abs(s) > 1.0:
        raise Refusal("height_out_of_range", z=round(z, 1))
    return math.degrees(math.asin(s))


def ik(x, y, z, yaw, g, limits=None):
    """Pose -> [q1, q2, q3, q4]. limits: [(min, max)] per joint, checked if given."""
    q4 = lift_for(g, z)
    psi = math.radians(yaw)
    ahead = _ahead(g, q4)
    tx, ty = x - ahead * math.cos(psi), y - ahead * math.sin(psi)      # the J3 axis
    L1, L2 = g["L1"], g["L2"]
    d2 = tx * tx + ty * ty
    c = (d2 - L1 * L1 - L2 * L2) / (2 * L1 * L2)
    if c > 1.0:
        raise Refusal("out_of_reach", x=round(x, 1), y=round(y, 1), over=round(math.sqrt(d2) - (L1 + L2), 1))
    if c < -1.0:
        raise Refusal("too_close", x=round(x, 1), y=round(y, 1))
    q2 = g.get("elbow", -1) * math.degrees(math.acos(c))
    r2 = math.radians(q2)
    q1 = math.degrees(math.atan2(ty, tx) - math.atan2(L2 * math.sin(r2), L1 + L2 * math.cos(r2)))
    q = [wrap(q1), q2, wrap(yaw - q1 - q2), q4]
    for i, (lo, hi) in enumerate(limits or ()):
        if not lo - 1e-6 <= q[i] <= hi + 1e-6:
            raise Refusal("joint_limit", joint=i + 1, angle=round(q[i], 1), min=lo, max=hi)
    return q
