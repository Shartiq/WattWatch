from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from history.statistics import summarize
from history.store import HistoryRecorder, HistoryStore, Sample


class HistoryTests(TestCase):
    def test_samples_are_rate_limited_and_missing_fields_stay_null(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "history.sqlite3"
            store = HistoryStore(path)
            recorder = HistoryRecorder(store)
            recorder.observe({"temperature": 31, "total_output_power": 0}, 1, 1001)
            recorder.observe({"temperature": 32}, 3, 1003)
            recorder.observe({"battery_pct": 80}, 32, 1032)
            recorder.reset()
            recorder.observe({"total_input_power": 54}, 33, 1033)

            first, second, third = HistoryStore(path).between(1000, 1040)
            self.assertEqual(first.output_w, 0)
            self.assertIsNone(first.battery)
            self.assertEqual(second.temperature, 32)
            self.assertIsNone(second.output_w)
            self.assertIsNone(third.temperature)
            self.assertEqual(first.session, second.session)
            self.assertNotEqual(second.session, third.session)

    def test_energy_trapezoid_and_partial_interval(self):
        samples = [
            Sample(0, "a", 50, 0, 0, 20),
            Sample(60, "a", 51, 120, 240, 21),
        ]
        result = summarize(samples, 30, 60)
        self.assertAlmostEqual(result.input_average, 90)
        self.assertAlmostEqual(result.output_wh, 1.5)
        self.assertEqual(result.output_peak, 240)
        self.assertEqual(result.charging_seconds, 30)

    def test_disconnect_stale_gaps_and_missing_values_do_not_create_energy(self):
        samples = [
            Sample(0, "a", 80, 200, 400),
            Sample(30, "b", 70, 200, 400),
            Sample(180, "b", 60, 200, 400),
            Sample(210, "b", 60, 0, None),
            Sample(240, "b", 60, 0, 0),
        ]
        result = summarize(samples, 0, 240)
        self.assertIsNone(result.output_wh)
        self.assertAlmostEqual(result.input_wh, 100 * 30 / 3600)
        self.assertEqual(result.battery_change, -20)
        self.assertIsNone(result.max_temperature)

    def test_zero_is_a_real_observation(self):
        samples = [Sample(0, "a", 80, 0, 0), Sample(30, "a", 80, 0, 0)]
        result = summarize(samples, 0, 30)
        self.assertEqual(result.output_wh, 0)
        self.assertEqual(result.charging_seconds, 0)
        self.assertEqual(result.discharging_seconds, 0)
