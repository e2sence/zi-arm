"""What the arm needs from the outside: a bus that exchanges one frame with every controller.

Implementations live in zi_arm/drivers. The same contract test runs against each of them
(tests/test_bus_contract.py)."""
from typing import Dict, NamedTuple, Optional, Protocol, runtime_checkable

MODE_STOPPED, MODE_FAULT, MODE_POSITION, MODE_TIMEOUT = 0, 1, 10, 11
MODE_NAMES = {MODE_STOPPED: "off", MODE_FAULT: "fault", MODE_POSITION: "position", MODE_TIMEOUT: "timeout"}


class Command(NamedTuple):
    """Go to a position (turns) under limits; feedforward is torque added on top of the controller's own."""
    position: float
    velocity: float
    accel: float
    torque: float
    feedforward: float = 0.0


class AxisState(NamedTuple):
    position: float        # turns
    velocity: float        # turns per second
    torque: float          # N*m
    mode: int              # MODE_*
    fault: int             # controller fault code, 0 when none
    done: bool             # the commanded trajectory is complete; after a new target, the first few answers still speak of the old one
    voltage: float = 0.0   # supply voltage at the controller, V
    temperature: float = 0.0   # of the controller's board, degrees C


class Bus(Protocol):
    async def exchange(self, commands: Dict[int, Optional[Command]], dt: float) -> Dict[int, AxisState]:
        """Send one command per controller id (None = motor off); return the state of those that answered."""

    async def close(self) -> None:
        """Release the hardware."""


@runtime_checkable
class Pushable(Protocol):
    """A bus whose joints can be moved by a hand while their motors are off. Only a simulation is."""

    def push(self, cid: int, turns: float) -> None:
        ...


class Garbled(Exception):
    """A controller answered a question about its settings with something else than the answer."""


@runtime_checkable
class Tunable(Protocol):
    """A bus whose controllers keep settings of their own (gains, limits, current) by name."""

    async def read_settings(self, cid: int, names) -> Dict[str, Optional[float]]:
        """The controller's present values; None for one it holds as not-a-number (unset)."""

    async def write_settings(self, cid: int, values: Dict[str, float]) -> None:
        """Set the values and make the controller keep them over a power cycle. Moves nothing."""

    async def set_output(self, cid: int, turns: float) -> None:
        """Make the controller count the place where its joint stands now as `turns`, and keep that
        over a power cycle. Moves nothing; only for a motor that is off."""
