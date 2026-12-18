"""Settings and the JSON file store."""
import json
import os
import tempfile
import unittest

from tests.helpers import settings
from zi_arm import config
from zi_arm.adapters.jsonfile import JsonFile


class Config(unittest.TestCase):
    def test_example_settings_are_valid(self):
        cfg = config.load(sim=True) if not os.path.exists(os.path.join(config.ROOT, "arm.json")) else settings(False)
        config.check(cfg)
        self.assertEqual(len(cfg["joints"]), 3)

    def test_sim_start(self):
        start = config.sim_start({"joints": [{"id": 7, "zero": 0.1, "sign": -1, "sim_start": 90}, {"id": 8}]})
        self.assertEqual(start, {7: 0.1 - 0.25, 8: 0.0})

    def test_bad_settings_are_named(self):
        good = settings(False)
        for change, word in ((lambda c: c.pop("geometry"), "geometry"),
                             (lambda c: c["geometry"].update(L1="long"), "geometry.L1"),
                             (lambda c: c["geometry"].pop("lens_height"), "geometry.lens_height"),
                             # a file of the arm with a lift: a fourth joint, lens_ahead counted from the bars' end
                             (lambda c: c["joints"].append(dict(c["joints"][2], name="J4", id=4)), "3 joints"),
                             (lambda c: c["geometry"].update(lift_bar=150.0), "lift_bar"),
                             (lambda c: c["joints"][1].update(id=c["joints"][0]["id"]), "share"),
                             (lambda c: c["joints"][0].update(sign=2), "sign"),
                             (lambda c: c["joints"][0].update(min=10, max=5), "min"),
                             (lambda c: c["joints"][0].update(max=180), "inside -180..180"),
                             (lambda c: c["joints"][0].pop("max"), "max")):
            cfg = json.loads(json.dumps(good))
            change(cfg)
            with self.assertRaises(config.ConfigError) as r:
                config.check(cfg)
            self.assertIn(word, str(r.exception))

    def test_missing_and_broken_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(config.ConfigError):
                config.load(os.path.join(tmp, "none.json"))
            path = os.path.join(tmp, "arm.json")
            with open(path, "w") as f:
                f.write("{broken")
            with self.assertRaises(config.ConfigError):
                config.load(path)


class InspectionSettings(unittest.TestCase):
    def write(self, tmp, text):
        path = os.path.join(tmp, "inspect.json")
        with open(path, "w") as f:
            f.write(text)
        return path

    def test_absent_means_not_set_up(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(config.load_inspection(os.path.join(tmp, "inspect.json")))

    def test_read_and_trimmed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, '{"url": " https://zi ", "key": "apk_1", "station": "robot-1", "extra": 1}')
            self.assertEqual(config.load_inspection(path), {"url": "https://zi", "key": "apk_1", "station": "robot-1"})

    def test_incomplete_or_broken_is_named(self):
        with tempfile.TemporaryDirectory() as tmp:
            for text, word in (('{"url": "https://zi", "key": ""}', "key"), ('{"url": "x", "key": "k"}', "station"), ("{", "JSON")):
                with self.assertRaises(config.ConfigError) as r:
                    config.load_inspection(self.write(tmp, text))
                self.assertIn(word, str(r.exception))

    def test_the_example_file_is_valid(self):
        self.assertEqual(sorted(config.load_inspection(os.path.join(config.ROOT, "inspect.example.json"))), ["key", "station", "url"])


class Store(unittest.TestCase):
    def test_round_trip_and_first_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = JsonFile(os.path.join(tmp, "p.json"))
            self.assertEqual(store.load(), {})
            store.save({"рецепт": {"steps": []}})
            self.assertEqual(JsonFile(store.path).load(), {"рецепт": {"steps": []}})
            self.assertEqual(os.listdir(tmp), ["p.json"])              # no temporary file left behind

    def test_a_failed_save_keeps_the_old_document(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = JsonFile(os.path.join(tmp, "p.json"))
            store.save({"a": 1})
            with self.assertRaises(TypeError):
                store.save({"a": object()})
            self.assertEqual(store.load(), {"a": 1})
