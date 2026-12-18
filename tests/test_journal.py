"""The motion journal: what is recorded, when it is saved, how it is kept."""
import asyncio
import json
import os
import tempfile
import threading
import unittest
from unittest import mock

from tests.helpers import MemoryStore, run
from zi_arm.adapters.journaldir import JournalDir
from zi_arm.app import commands
from zi_arm.adapters.journaldir import PIECE
from zi_arm.app.journal import AFTER_S, COLUMNS, KEEP_S, PERIOD_S, Recorder, recording
from zi_arm.app.programs import Programs
from zi_arm.app.session import Session
from zi_arm.domain.errors import Refusal


class MemoryArchive:
    def __init__(self):
        self.saved = {}
        self.threads = set()                           # every thread that did the archive's work

    def save(self, name, document):
        self.threads.add(threading.current_thread())
        self.saved[name] = document

    def names(self):
        self.threads.add(threading.current_thread())
        return sorted(self.saved, reverse=True)

    def read(self, name):
        self.threads.add(threading.current_thread())
        return json.dumps(self.saved[name]).encode("utf-8")


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def station(body):
    async def with_arm(arm):
        s = Session(arm, Programs(MemoryStore()), True)
        clock, archive = Clock(), MemoryArchive()
        s.recorder = Recorder(s, archive, clock)

        def tick(seconds=PERIOD_S):
            """Advance the recorder's clock sample by sample, without waiting."""
            for _ in range(max(1, round(seconds / PERIOD_S))):
                clock.now += PERIOD_S
                s.recorder.sample()
        return await body(s, archive, tick)
    return run(with_arm)


class Journal(unittest.TestCase):
    def test_a_recording_holds_the_last_two_minutes_ending_at_zero(self):
        async def body(s, archive, tick):
            tick(KEEP_S + 30)
            name = (await commands.execute(s, {"op": "journal_save", "label": "trial run"}))["name"]
            return name, archive.saved[name]
        name, rec = station(body)
        self.assertTrue(name.endswith("-trial_run"), name)
        self.assertEqual(rec["columns"], COLUMNS)
        self.assertEqual(len(rec["rows"]), int(KEEP_S / PERIOD_S))
        self.assertEqual(rec["rows"][-1][0], 0.0)
        self.assertAlmostEqual(rec["rows"][0][0], -(KEEP_S - PERIOD_S), delta=PERIOD_S)    # saving takes a sample too
        t, q, target, pose, torque, mode, voltage, temperature = rec["rows"][-1]
        self.assertEqual((len(q), target, len(pose), len(torque), mode), (3, [None] * 3, 3, 3, ["off"] * 3))
        self.assertEqual((voltage, temperature), ([48.0] * 3, [25] * 3))
        self.assertEqual((rec["reason"], rec["period"]), ("trial run", PERIOD_S))

    def test_what_happened_is_in_the_events(self):
        async def body(s, archive, tick):
            tick()
            await commands.execute(s, {"op": "power"})
            tick()
            await commands.execute(s, {"op": "goto", "x": 500, "y": 0})
            while s.moving():
                await asyncio.sleep(0.01)
                tick()
            tick()
            name, written = s.recorder.save("x")
            await written
            return archive.saved[name]
        rec = station(body)
        notes = [e["value"]["code"] for e in rec["events"] if e["kind"] == "note"]
        self.assertEqual(notes, ["powered", "arrived"])
        self.assertTrue(all(e["t"] <= 0 for e in rec["events"]))
        self.assertNotEqual(rec["rows"][0][1], rec["rows"][-1][1])       # the motion is in the rows
        self.assertEqual(rec["rows"][-1][5], ["position"] * 3)

    def test_saving_on_request_holds_what_happened_since_the_last_sample(self):
        async def body(s, archive, tick):
            tick()
            await commands.execute(s, {"op": "power"})           # between two samples
            name = (await commands.execute(s, {"op": "journal_save"}))["name"]
            return archive.saved[name]
        rec = station(body)
        self.assertEqual([(e["value"]["code"], e["t"]) for e in rec["events"]], [("powered", 0.0)])
        self.assertEqual((len(rec["rows"]), rec["rows"][-1][0]), (2, 0.0))

    def test_a_failed_motion_saves_a_recording_by_itself_a_moment_later(self):
        async def body(s, archive, tick):
            tick()
            s.note = {"kind": "refused", "code": "move_timeout", "params": {"seconds": 30}}
            tick()
            early = list(archive.saved)
            tick(AFTER_S + PERIOD_S)
            await asyncio.sleep(0.05)                   # the writing runs in a worker thread
            first = list(archive.saved)
            tick(5.0)                                   # the same failure is not saved twice
            return early, first, list(archive.saved)
        early, first, later = station(body)
        self.assertEqual(early, [])
        self.assertEqual(len(first), 1)
        self.assertTrue(first[0].endswith("-move_timeout"))
        self.assertEqual(later, first)

    def test_an_ordinary_note_saves_nothing(self):
        async def body(s, archive, tick):
            s.say("done", "arrived")
            tick(AFTER_S * 3)
            return list(archive.saved)
        self.assertEqual(station(body), [])

    def test_commands(self):
        async def body(s, archive, tick):
            tick(1.0)
            a = (await commands.execute(s, {"op": "journal_save"}))["name"]
            listed = (await commands.execute(s, {"op": "journal_list"}))["names"]
            loaded = json.loads(await recording(s, {"name": a}))
            with self.assertRaises(Refusal) as missing:
                await recording(s, {"name": "nope"})
            s.recorder = None
            with self.assertRaises(Refusal) as off:
                await commands.execute(s, {"op": "journal_list"})
            self.assertNotIn(threading.current_thread(), archive.threads)      # the loop never did file work (D33)
            return a, listed, loaded["name"], missing.exception.code, off.exception.code
        a, listed, loaded, missing, off = station(body)
        self.assertTrue(a.endswith("-manual"))
        self.assertEqual((listed, loaded, missing, off), ([a], a, "no_recording", "bad_command"))


class Folder(unittest.TestCase):
    def test_newest_first_and_only_the_newest_are_kept(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = JournalDir(os.path.join(tmp, "journal"), keep=3)
            self.assertEqual(d.names(), [])
            for i in range(5):
                d.save("20261205-10000%d-manual" % i, {"name": i})
            self.assertEqual(d.names(), ["20261205-100004-manual", "20261205-100003-manual", "20261205-100002-manual"])
            self.assertEqual(d.read("20261205-100004-manual"), b'{"name":4}')
            self.assertEqual(len(os.listdir(d.folder)), 3)

    def test_a_name_is_never_a_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = JournalDir(tmp)
            for name in ("../secret", "a/b", "", "x.json", "nope"):
                with self.assertRaises(KeyError):
                    d.read(name)
            with self.assertRaises(KeyError):
                d.save("../evil", {})

    def test_a_recording_written_in_pieces_is_the_same_document(self):
        rows = [[round(i * 0.05, 3), [1.5, None, -3, 4], ["position", "off"]] for i in range(PIECE * 2 + 7)]
        for document in ({"name": "длинная", "rows": rows, "events": [], "columns": ["t"], "period": 0.05},
                         {"rows": rows[:PIECE]}, {"rows": rows[:1], "events": [{"t": -1, "value": {"code": "x"}}]}, {}):
            with tempfile.TemporaryDirectory() as tmp:
                d = JournalDir(tmp)
                d.save("a", document)
                self.assertEqual(json.loads(d.read("a").decode("utf-8")), document)
                self.assertEqual(os.listdir(tmp), ["a.json"])                # nothing half-written is left

    def test_writing_pauses_after_every_piece_so_that_other_threads_run(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch("zi_arm.adapters.journaldir.time.sleep") as pause:
            JournalDir(tmp).save("a", {"rows": list(range(PIECE * 3 + 1)), "events": [1], "name": "a"})
        self.assertEqual(pause.call_count, 4 + 1)
