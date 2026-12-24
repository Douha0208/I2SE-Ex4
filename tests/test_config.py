import copy
import json
import tempfile
import unittest
from pathlib import Path

import helpers  # noqa: F401  (finds src/)
import config


class ConfigTest(unittest.TestCase):
    def load_changed(self, section, name, **change):
        data = json.loads(config.CONFIG_FILE.read_text(encoding="utf-8"))
        data = copy.deepcopy(data)
        data[section][name].update(change)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "config.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            return config.load(path)

    def test_the_real_file_is_valid(self):
        self.assertEqual(config.load()["car"]["port"], 23458)

    def test_every_value_says_where_it_comes_from(self):
        with self.assertRaises(ValueError):
            self.load_changed("car", "throttle_full", source="dunno")

    def test_dangerous_values_are_refused(self):
        for section, name, value in [("car", "throttle_start", 100), ("car", "throttle_full", 300),
                                     ("car", "steering_center", 10), ("safety", "trip_s", 0.1),
                                     ("safety", "trip_s", 60), ("controller", "speed_max", 120)]:
            with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                self.load_changed(section, name, value=value)


if __name__ == "__main__":
    unittest.main()
