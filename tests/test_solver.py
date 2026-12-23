import unittest

from models import Doctor, Shift, ShiftType, Hospital
from constraints import AvailabilityConstraint
from solver import Solver


class TestSolver(unittest.TestCase):
    """Testy samotného solveru."""

    def setUp(self):
        self.doctors = [
            Doctor(1, "Adam"),
            Doctor(2, "Barbora")
        ]

        self.shifts = [
            Shift("2026-01-05", ShiftType.DAY, 1),
            Shift("2026-01-05", ShiftType.NIGHT, 1)
        ]

        self.hospital = Hospital(
            "Testovací nemocnice",
            self.doctors,
            self.shifts
        )

    def test_find_all_solutions(self):
        """Solver najde všechny možné kombinace lékařů."""
        solver = Solver(self.hospital)

        solutions = list(solver.find_solutions())

        self.assertEqual(len(solutions), 4)
        self.assertEqual(solver.solutions_found, 4)

        for solution in solutions:
            self.assertTrue(solution.is_complete(self.hospital))

    def test_solution_limit(self):
        """Solver respektuje maximální počet řešení."""
        solver = Solver(self.hospital)

        solutions = list(solver.find_solutions(max_solutions=2))

        self.assertEqual(len(solutions), 2)
        self.assertEqual(solver.solutions_found, 2)

    def test_no_solution(self):
        """Solver vrátí prázdný výsledek, pokud řešení neexistuje."""
        doctors = [
            Doctor(
                1,
                "Adam",
                allowed_shift_types={ShiftType.DAY}
            ),
            Doctor(
                2,
                "Barbora",
                allowed_shift_types={ShiftType.DAY}
            )
        ]

        shifts = [
            Shift("2026-01-05", ShiftType.NIGHT, 1)
        ]

        hospital = Hospital(
            "Testovací nemocnice",
            doctors,
            shifts
        )

        constraints = [AvailabilityConstraint()]
        solver = Solver(hospital, constraints)

        solutions = list(solver.find_solutions())

        self.assertEqual(len(solutions), 0)
        self.assertEqual(solver.solutions_found, 0)

    def test_zero_solution_limit_is_invalid(self):
        """Nulový limit není povolen."""
        solver = Solver(self.hospital)

        with self.assertRaises(ValueError):
            solver.find_solutions(max_solutions=0)

    def test_non_integer_solution_limit_is_invalid(self):
        """Limit musí být celé číslo."""
        solver = Solver(self.hospital)

        with self.assertRaises(TypeError):
            solver.find_solutions(max_solutions=2.5)


if __name__ == "__main__":
    unittest.main()
