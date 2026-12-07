"""Timing of a joint move: every controller runs its own speed/acceleration-limited profile,
so joints that start together arrive together only if each is given the right limits."""
import math


def shape(distance, velocity, accel):
    """The speed-against-time picture of a move from rest to rest under a speed and an acceleration
    limit: {"time": all of it, "ramp": speeding up (slowing down takes as long), "peak": the highest
    speed}. A trapezoid, or a triangle when the distance is too short to reach the speed limit."""
    d = abs(distance)
    if d <= 0:
        return {"time": 0.0, "ramp": 0.0, "peak": 0.0}
    if d < velocity * velocity / accel:                # never reaches full speed
        ramp = math.sqrt(d / accel)
        return {"time": 2.0 * ramp, "ramp": ramp, "peak": accel * ramp}
    return {"time": d / velocity + velocity / accel, "ramp": velocity / accel, "peak": velocity}


def travel_time(distance, velocity, accel):
    """Seconds to cover a distance from rest to rest under a speed and an acceleration limit."""
    return shape(distance, velocity, accel)["time"]


def paced(distances, limits):
    """Limits that make every joint take as long as the slowest one.

    distances {id: turns}, limits {id: (velocity, accel)} -> {id: (velocity, accel)}.
    Stretching a profile in time by 1/k means velocity * k and accel * k**2."""
    times = {i: travel_time(d, *limits[i]) for i, d in distances.items()}
    total = max(times.values()) if times else 0.0
    out = {}
    for i, t in times.items():
        v, a = limits[i]
        k = t / total if total > 0 else 0.0
        out[i] = (max(v * k, 1e-3), max(a * k * k, 1e-3)) if k > 0 else (v, a)
    return out
