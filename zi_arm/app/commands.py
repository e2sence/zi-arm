"""Every command the station takes, by name. docs/PROTOCOL.md describes them for a client."""
import inspect

from . import editor, journal, manual, pace, pictures, register, runner, setup, tuning
from ..domain.errors import Refusal

COMMANDS = dict(manual.COMMANDS, **editor.COMMANDS, **runner.COMMANDS, **setup.COMMANDS, **journal.COMMANDS,
                **tuning.COMMANDS, **pace.COMMANDS, **pictures.COMMANDS,
                **register.COMMANDS)


async def execute(session, msg):
    """Carry out one command; the reply's fields, or Refusal."""
    if not isinstance(msg, dict) or msg.get("op") not in COMMANDS:
        raise Refusal("bad_command", field="op")
    result = COMMANDS[msg["op"]](session, msg)
    if inspect.isawaitable(result):
        result = await result
    session.seq += 1
    return result or {}
