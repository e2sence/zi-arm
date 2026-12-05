"""Timing of a joint move: every controller runs its own speed/acceleration-limited profile,
so joints that start together arrive together only if each is given the right limits."""
import math


def travel_time(distance, velocity, accel):
    """Seconds to cover a distance from rest to rest under a speed and an acceleration limit."""
    d = abs(distance)
    if d <= 0:
        return 0.0
    if d < velocity * velocity / accel:                # never reaches full speed
        return 2.0 * math.sqrt(d / accel)
    return d / velocity + velocity / accel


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
