import json
import tempfile
import unittest
from pathlib import Path

from exporter import export_schedules
from models import (
    Assignment,
    Doctor,
    Hospital,
    Schedule,
    Shift,
    ShiftType
)


class TestExporter(unittest.TestCase):
    def setUp(self):
        self.doctor = Doctor(1, "Adam")
        self.day_shift = Shift("2027-01-04", ShiftType.DAY, 1)
        self.night_shift = Shift("2027-01-04", ShiftType.NIGHT, 1)

        self.hospital = Hospital(
            "Testovací nemocnice",
            [self.doctor],
            [self.day_shift, self.night_shift],
            planning_days=1
        )

        self.schedule = Schedule([
            Assignment(self.night_shift, [self.doctor]),
            Assignment(self.day_shift, [self.doctor])
        ])

    def test_exports_schedules_to_json(self):
        with tempfile.TemporaryDirectory() as directory:
            output_file = Path(directory) / "results.json"

            result = export_schedules(
                [self.schedule],
                self.hospital,
                output_file
            )

            self.assertEqual(result, str(output_file.resolve()))
            self.assertTrue(output_file.exists())

            with output_file.open(encoding="utf-8") as file:
                data = json.load(file)

        self.assertEqual(data["hospital"], "Testovací nemocnice")
        self.assertEqual(data["planning_days"], 1)
        self.assertEqual(data["solution_count"], 1)
        self.assertEqual(len(data["solutions"]), 1)
        self.assertTrue(data["solutions"][0]["is_complete"])
        self.assertEqual(
            [
                assignment["shift_type"]
                for assignment in data["solutions"][0]["assignments"]
            ],
            ["DAY", "NIGHT"]
        )
        self.assertEqual(
            data["solutions"][0]["assignments"][0]["doctors"][0],
            {"id": 1, "name": "Adam"}
        )

    def test_exports_empty_result_list(self):
        with tempfile.TemporaryDirectory() as directory:
            output_file = Path(directory) / "results.json"

            export_schedules([], self.hospital, output_file)

            with output_file.open(encoding="utf-8") as file:
                data = json.load(file)

        self.assertEqual(data["solution_count"], 0)
        self.assertEqual(data["solutions"], [])

    def test_rejects_invalid_schedules(self):
        with self.assertRaises(TypeError):
            export_schedules("not a list", self.hospital)

    def test_rejects_invalid_hospital(self):
        with self.assertRaises(TypeError):
            export_schedules([], object())


if __name__ == "__main__":
    unittest.main()
