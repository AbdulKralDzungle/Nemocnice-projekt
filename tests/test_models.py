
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


class TestSchedule(unittest.TestCase):

    def setUp(self):
        """
        Připraví lékaře, směny a nemocnici pro jednotlivé testy.
        """

        self.adam = Doctor(1, "Adam")
        self.barbora = Doctor(2, "Barbora")

        self.day_shift = Shift(
            "2026-12-23",
            ShiftType.DAY,
            1
        )

        self.night_shift = Shift(
            "2026-12-23",
            ShiftType.NIGHT,
            1
        )

        self.hospital = Hospital(
            "Testovací oddělení",
            [self.adam, self.barbora],
            [self.day_shift, self.night_shift],
            1
        )

        self.schedule = Schedule()

    def test_empty_schedule_is_not_complete(self):
        """Prázdný rozpis nesmí být označen jako kompletní."""

        self.assertFalse(self.schedule.is_complete(self.hospital))

    def test_incomplete_schedule(self):
        """Rozpis s jednou neobsazenou směnou není kompletní."""

        self.schedule.add_assignment(
            Assignment(self.day_shift, [self.adam])
        )

        self.assertFalse(self.schedule.is_complete(self.hospital))

    def test_complete_schedule(self):
        """Rozpis se všemi obsazenými směnami je kompletní."""

        self.schedule.add_assignment(
            Assignment(self.day_shift, [self.adam])
        )

        self.schedule.add_assignment(
            Assignment(self.night_shift, [self.barbora])
        )

        self.assertTrue(self.schedule.is_complete(self.hospital))

    def test_get_doctor_assignments(self):
        """Ověří vyhledání všech služeb konkrétního lékaře."""

        self.schedule.add_assignment(
            Assignment(self.day_shift, [self.adam])
        )

        self.schedule.add_assignment(
            Assignment(self.night_shift, [self.barbora])
        )

        adam_assignments = self.schedule.get_doctor_assignments(self.adam)
        barbora_assignments = self.schedule.get_doctor_assignments(self.barbora)

        self.assertEqual(len(adam_assignments), 1)
        self.assertEqual(len(barbora_assignments), 1)

        self.assertEqual(
            adam_assignments[0].shift.shift_type,
            ShiftType.DAY
        )

    def test_duplicate_assignment(self):
        """Stejná směna nesmí být přidána do rozpisu dvakrát."""

        self.schedule.add_assignment(
            Assignment(self.day_shift, [self.adam])
        )

        with self.assertRaises(ValueError):
            self.schedule.add_assignment(
                Assignment(self.day_shift, [self.barbora])
            )


class TestInputValidation(unittest.TestCase):

    def test_invalid_doctor_id(self):
        """ID lékaře musí být kladné celé číslo."""

        with self.assertRaises(ValueError):
            Doctor(0, "Adam")

    def test_invalid_shift_date(self):
        """Datum směny musí mít správný formát a existovat."""

        with self.assertRaises(ValueError):
            Shift("neplatne-datum", ShiftType.DAY, 1)

    def test_invalid_shift_type(self):
        """Směna musí mít platný typ."""

        with self.assertRaises(TypeError):
            Shift("2026-12-23", "DAY", 1)

    def test_missing_solution_limit(self):
        """Režim LIMIT vyžaduje zadaný počet řešení."""

        with self.assertRaises(ValueError):
            SearchConfig(SearchMode.LIMIT, 2)

    def test_invalid_worker_count(self):
        """Počet pracovníků musí být kladný."""

        with self.assertRaises(ValueError):
            SearchConfig(SearchMode.UNLIMITED, 0)

    def test_invalid_minimum_shifts(self):
        """Minimální počet služeb nesmí být záporný."""

        with self.assertRaises(ValueError):
            Doctor(1, "Adam", min_shifts=-1)


if __name__ == "__main__":
    unittest.main()

