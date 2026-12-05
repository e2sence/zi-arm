"""What the application needs from the outside. Implementations live in zi_arm/adapters."""
from typing import Protocol


class Store(Protocol):
    """Keeps one JSON-like document between runs."""

    def load(self) -> dict:
        """The stored document, or {} when nothing has been stored yet."""

    def save(self, data: dict) -> None:
        """Replace the stored document."""
