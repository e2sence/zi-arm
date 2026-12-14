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

    The service takes every frame itself from the phone paired as this station's camera. What
    it saw comes back as a reference ("image", "zone_image"; "" when there is none), turned into
    a picture by `picture`; pictures are JPEG or PNG bytes. Every method raises Refusal:
    `inspection_unreachable` when the service cannot be reached, `inspection_refused` (reason,
    text; image when the refused frame can be seen) when it says no.
    """

    async def open(self, recipe: str) -> list:
        """Load a recipe; the zones it has, [{"n": 1, "label": "XP1"}, ...]."""

    async def camera(self, new: bool = False) -> dict:
        """Pair the phone: {"url", "qr": [rows of "0"/"1"], "online"}. new replaces the link."""

    async def board(self) -> dict:
        """Start a board from a frame of its code: {"serial", "previous", "image"} (previous: times
        inspected before)."""

    async def zone(self, n: int) -> dict:
        """Check zone n from a frame: {"zone", "label", "status", "verdict", "image", "zone_image"};
        status is ok, warn, defect or not_matched. image is the frame with the zone outlined,
        zone_image the zone cut out of it and laid as the reference is."""

    async def try_zone(self, recipe: str, n: int) -> dict:
        """The same check as zone, of a recipe's zone, with no board and nothing written: for
        teaching the points. The answer of zone plus "fit": how the frame sits on the zone
        (docs/PROTOCOL.md, command `zone_try`), or None when the service cannot tell."""

    async def reference(self, recipe: str, n: int) -> bytes:
        """Zone n of a recipe cut out of its reference picture."""

    async def frame(self) -> bytes:
        """What the phone sees now, a small picture; nothing is checked or kept."""

    async def picture(self, ref: str) -> bytes:
        """The picture behind a reference from an answer. The service keeps it for minutes only."""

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
