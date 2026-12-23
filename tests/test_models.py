
import unittest

from models import (
    Doctor,
    Shift,
    Assignment,
    Schedule,
    Hospital,
    ShiftType,
    SearchMode,
    SearchConfig
)


class TestDoctor(unittest.TestCase):

    def setUp(self):
        self.doctor = Doctor(1, "Adam")

    def test_valid_name_change(self):
        self.doctor.name = "Adam Novák"
        self.assertEqual(self.doctor.name, "Adam Novák")

    def test_invalid_name_change(self):
        with self.assertRaises(ValueError):
            self.doctor.name = ""

    def test_invalid_max_shifts(self):
        with self.assertRaises(ValueError):
            self.doctor.max_shifts = -1

    def test_invalid_shift_type(self):
        with self.assertRaises(TypeError):
            self.doctor.allowed_shift_types = {"DAY"}

    def test_invalid_unavailable_date(self):
        with self.assertRaises(ValueError):
            self.doctor.unavailable_days = {"zítra"}


class TestShift(unittest.TestCase):

    def test_invalid_date(self):
        with self.assertRaises(ValueError):
            Shift("neplatné datum", ShiftType.DAY, 1)

    def test_invalid_type(self):
        with self.assertRaises(TypeError):
            Shift("2026-12-23", "DAY", 1)

    def test_invalid_doctor_count(self):
        with self.assertRaises(ValueError):
            Shift("2026-12-23", ShiftType.DAY, 0)


class TestAssignment(unittest.TestCase):

    def test_duplicate_doctor(self):
        adam = Doctor(1, "Adam")
        shift = Shift("2026-12-23", ShiftType.DAY, 2)

        with self.assertRaises(ValueError):
            Assignment(shift, [adam, adam])


class TestSchedule(unittest.TestCase):

    def setUp(self):
        self.adam = Doctor(1, "Adam")
        self.shift = Shift("2026-12-23", ShiftType.DAY, 1)
        self.schedule = Schedule()

    def test_add_assignment(self):
        assignment = Assignment(self.shift, [self.adam])

        self.schedule.add_assignment(assignment)

        self.assertEqual(len(self.schedule.assignments), 1)

    def test_duplicate_shift(self):
        self.schedule.add_assignment(
            Assignment(self.shift, [self.adam])
        )

        with self.assertRaises(ValueError):
            self.schedule.add_assignment(
                Assignment(self.shift, [self.adam])
            )


class TestHospital(unittest.TestCase):

    def test_duplicate_doctor_ids(self):
        adam = Doctor(1, "Adam")
        another_adam = Doctor(1, "Adam 2")

        with self.assertRaises(ValueError):
            Hospital("Oddělení", [adam, another_adam], [])

    def test_duplicate_shifts(self):
        shift = Shift("2026-12-23", ShiftType.DAY, 1)

        with self.assertRaises(ValueError):
            Hospital("Oddělení", [], [shift, shift])


class TestSearchConfig(unittest.TestCase):

    def test_valid_limit(self):
        config = SearchConfig(SearchMode.LIMIT, 2, solution_limit=10)

        self.assertEqual(config.solution_limit, 10)

    def test_missing_limit(self):
        with self.assertRaises(ValueError):
            SearchConfig(SearchMode.LIMIT, 2)

    def test_invalid_worker_count(self):
        with self.assertRaises(ValueError):
            SearchConfig(SearchMode.UNLIMITED, 0)

    def test_invalid_timeout(self):
        with self.assertRaises(ValueError):
            SearchConfig(SearchMode.TIMEOUT, 2, timeout_seconds=-5)


if __name__ == "__main__":
    unittest.main()

