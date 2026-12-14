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

Geometry g: {"L1", "L2", "lift_bar", "lens_ahead", "lens_height", "elbow", "zero_pose"}; lens_ahead
is the lens's distance ahead of the bar's end, lens_height its height with the bars level.

Every joint reads zero in the zero pose. Without "zero_pose" that is the straight arm along X with
the bars level. "zero_pose": [a1, a2, a3, a4] puts it elsewhere: the shoulder turned a1 from X, the
elbow bent a2 from the straight arm, the head turned a3 from link 2, the bars a4 from the level.
A working pose is chosen, so that the joints travel little either way from zero (D37).
"""
import math

from .errors import Refusal


def wrap(deg):
    return (deg + 180.0) % 360.0 - 180.0


def _zero(g):
    """The angles the kinematics counts for a pose in which every joint reads zero."""
    return g.get("zero_pose") or (0.0, 0.0, 0.0, 0.0)


def _ahead(g, lift):
    """How far the lens is ahead of the J3 axis; lift from the level, not from the joint's zero."""
    return g["lift_bar"] * math.cos(math.radians(lift)) + g["lens_ahead"]


def plan(q, g):
    """The arm from above: ([J1 axis, J2 axis, J3 axis, lens] as (x, y), the directions of link 1,
    link 2 and the head from the X axis, degrees)."""
    z = _zero(g)
    turn = [q[0] + z[0]]
    turn.append(turn[0] + q[1] + z[1])
    turn.append(turn[1] + q[2] + z[2])
    points = [(0.0, 0.0)]
    for length, a in zip((g["L1"], g["L2"], _ahead(g, q[3] + z[3])), turn):
        x, y = points[-1]
        points.append((x + length * math.cos(math.radians(a)), y + length * math.sin(math.radians(a))))
    return points, turn


def fk(q, g):
    """Joint angles -> (x, y, z, yaw)."""
    points, turn = plan(q, g)
    return (points[3][0], points[3][1], lens_z(g, q[3]), wrap(turn[2]))


def lens_z(g, lift):
    """Lens height with the lift joint at an angle."""
    return g["lens_height"] + g["lift_bar"] * math.sin(math.radians(lift + _zero(g)[3]))


def lift_for(g, z):
    """Lift joint angle that puts the lens at height z."""
    s = (z - g["lens_height"]) / g["lift_bar"]
    if abs(s) > 1.0:
        raise Refusal("height_out_of_range", z=round(z, 1))
    return math.degrees(math.asin(s)) - _zero(g)[3]


def ik(x, y, z, yaw, g, limits=None):
    """Pose -> [q1, q2, q3, q4]. limits: [(min, max)] per joint, checked if given."""
    zero = _zero(g)
    q4 = lift_for(g, z)
    psi = math.radians(yaw)
    ahead = _ahead(g, q4 + zero[3])
    tx, ty = x - ahead * math.cos(psi), y - ahead * math.sin(psi)      # the J3 axis
    L1, L2 = g["L1"], g["L2"]
    d2 = tx * tx + ty * ty
    c = (d2 - L1 * L1 - L2 * L2) / (2 * L1 * L2)
    if c > 1.0:
        raise Refusal("out_of_reach", x=round(x, 1), y=round(y, 1), over=round(math.sqrt(d2) - (L1 + L2), 1))
    if c < -1.0:
        raise Refusal("too_close", x=round(x, 1), y=round(y, 1))
    bend = g.get("elbow", -1) * math.degrees(math.acos(c))             # the angles from the straight arm
    r2 = math.radians(bend)
    swing = math.degrees(math.atan2(ty, tx) - math.atan2(L2 * math.sin(r2), L1 + L2 * math.cos(r2)))
    q = [wrap(swing - zero[0]), wrap(bend - zero[1]), wrap(yaw - swing - bend - zero[2]), q4]
    for i, (lo, hi) in enumerate(limits or ()):
        if not lo - 1e-6 <= q[i] <= hi + 1e-6:
            raise Refusal("joint_limit", joint=i + 1, angle=round(q[i], 1), min=lo, max=hi)
    return q
