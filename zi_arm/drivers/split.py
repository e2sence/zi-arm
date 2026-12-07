"""Two buses seen as one: the controllers that are installed, and stand-ins for the joints of an
arm that is not complete yet (settings: a joint with "absent": true; docs/DECISIONS.md, D25).
The stand-ins follow commands as simulated joints do, so everything above the bus has four joints."""


class SplitBus:
    def __init__(self, installed, stand_in, stand_in_ids):
        """installed, stand_in: buses; stand_in_ids: the controller ids the stand-in answers for."""
        self._installed = installed
        self._stand_in = stand_in
        self._ids = set(stand_in_ids)

    async def exchange(self, commands, dt):
        there = {i: c for i, c in commands.items() if i not in self._ids}
        absent = {i: c for i, c in commands.items() if i in self._ids}
        out = await self._installed.exchange(there, dt) if there else {}
        if absent:
            out.update(await self._stand_in.exchange(absent, dt))
        return out

    async def close(self):
        await self._stand_in.close()
        await self._installed.close()
