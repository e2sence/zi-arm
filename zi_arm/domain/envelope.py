"""The one place where the arm can hit itself, and how to go round it.

With the lift low the phone head is level with link 2. It runs into the link when the head
turn leaves a clear sector. Measured on the CAD assembly (docs/DECISIONS.md, D5):
below -26 degrees of lift, head turn past 122 or below -153.

Settings ("travel" in arm.json):
    joint   index of the lift joint            above   lift angle from which every head turn is safe
    turn    index of the head-turn joint       clear   [lo, hi] head turns that are safe at any lift
Without "clear" every head turn counts as unsafe with the lift low.
"""
from .errors import Refusal


class Envelope:
    def __init__(self, travel, tolerance=0.5):
        self.on = bool(travel)
        travel = travel or {}
        self.lift = travel.get("joint", 3)
        self.turn = travel.get("turn", 2)
        self.above = travel.get("above", 0.0)
        self.clear = travel.get("clear")
        self.tol = tolerance

    def _low(self, lift):
        return lift < self.above - self.tol

    def _in_link(self, a, b):
        """Does a head-turn sweep from a to b enter the link's sector?"""
        if not self.clear:
            return True
        return min(a, b) <= self.clear[0] or max(a, b) >= self.clear[1]

    def check(self, q):
        """Refuse a pose that stands inside the link."""
        if self.on and self.clear and self._low(q[self.lift]) and self._in_link(q[self.turn], q[self.turn]):
            raise Refusal("head_in_link", min_lift=self.above)

    def route(self, now, goal):
        """Legs of a move from joint angles now to goal: [(angles, settle)].

        angles has None for a joint that stays as it is; settle says whether the arm must come
        to rest at the end of the leg. A move whose head turn stays clear goes straight, all
        joints together. One that would pass through the link with the lift low goes round:
        lift, travel, lower."""
        if not self.on or len(goal) != len(now):
            return [(list(goal), True)]
        k = self.lift
        end = [g if g is not None else n for g, n in zip(goal, now)]
        self.check(end)
        turning = any(abs(e - n) > self.tol for i, (e, n) in enumerate(zip(end, now)) if i != k)
        low = self._low(now[k]) or self._low(end[k])
        if not turning or not low or not self._in_link(now[self.turn], end[self.turn]):
            return [(list(goal), True)]
        legs = []
        if self._low(now[k]):
            legs.append(([self.above if i == k else None for i in range(len(now))], False))
        legs.append(([max(end[k], self.above) if i == k else g for i, g in enumerate(goal)], not self._low(end[k])))
        if self._low(end[k]):
            legs.append(([end[k] if i == k else None for i in range(len(now))], True))
        return legs
