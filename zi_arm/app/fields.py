"""Reading the fields of a command. A missing or malformed field is a refusal, not a crash."""
from ..domain.errors import Refusal


def number(msg, key, default=None):
    try:
        return float(msg[key] if default is None else msg.get(key, default))
    except (KeyError, TypeError, ValueError):
        raise Refusal("bad_command", field=key)


def integer(msg, key, default=None):
    try:
        return int(msg[key] if default is None else msg.get(key, default))
    except (KeyError, TypeError, ValueError):
        raise Refusal("bad_command", field=key)


def text(msg, key):
    value = str(msg.get(key, "")).strip()
    if not value:
        raise Refusal("bad_command", field=key)
    return value


def angles(msg, key, count):
    """A list of joint angles; None entries are allowed and mean "leave this joint"."""
    value = msg.get(key)
    if not isinstance(value, list) or len(value) != count:
        raise Refusal("bad_command", field=key)
    try:
        return [None if v is None else float(v) for v in value]
    except (TypeError, ValueError):
        raise Refusal("bad_command", field=key)
