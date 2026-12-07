"""What the application needs from the outside. Implementations live in zi_arm/adapters."""
from typing import Protocol


class Store(Protocol):
    """Keeps one JSON-like document between runs."""

    def load(self) -> dict:
        """The stored document, or {} when nothing has been stored yet."""

    def save(self, data: dict) -> None:
        """Replace the stored document."""


class Inspector(Protocol):
    """The inspection service (Zone Inspect) as the station uses it: one board at a time.

    The service takes every frame itself from the phone paired as this station's camera; no
    picture passes through this program. Every method raises Refusal: `inspection_unreachable`
    when the service cannot be reached, `inspection_refused` (reason, text) when it says no.
    """

    async def open(self, recipe: str) -> list:
        """Load a recipe; the zones it has, [{"n": 1, "label": "XP1"}, ...]."""

    async def camera(self, new: bool = False) -> dict:
        """Pair the phone: {"url", "qr": [rows of "0"/"1"], "online"}. new replaces the link."""

    async def board(self) -> dict:
        """Start a board from a frame of its code: {"serial", "previous"} (times inspected before)."""

    async def zone(self, n: int) -> dict:
        """Check zone n from a frame: {"zone", "label", "status", "verdict"};
        status is ok, warn, defect or not_matched."""

    async def finish(self) -> dict:
        """Save the board: {"serial", "verdict": "pass" | "fail", "reason", "url"}."""

    async def abort(self) -> None:
        """Drop the board in work; nothing is saved."""


class Archive(Protocol):
    """Keeps named recordings between runs (the motion journal)."""

    def save(self, name: str, document: dict) -> None:
        """Store a recording under a name; old recordings may be discarded to make room.
        Like the other two, called from a worker thread, never from the command cycle's loop."""

    def names(self) -> list:
        """Names of the stored recordings, newest first."""

    def read(self, name: str) -> bytes:
        """A stored recording as JSON text, as it was written; KeyError when there is none by that name."""
