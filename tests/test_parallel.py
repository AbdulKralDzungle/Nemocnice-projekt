import unittest

from models import Doctor, Shift, ShiftType, Hospital
from constraints import AvailabilityConstraint
from parallel import ParallelSolver


class TestParallelSolver(unittest.TestCase):
    """Testy paralelního vyhledávání rozvrhů."""

    def setUp(self):
        self.doctors = [
            Doctor(1, "Adam"),
            Doctor(2, "Barbora")
        ]

        self.shifts = [
            Shift("2026-01-05", ShiftType.DAY, 1),
            Shift("2026-01-06", ShiftType.DAY, 1)
        ]

        self.hospital = Hospital(
            "Testovací nemocnice",
            self.doctors,
            self.shifts
        )

    def test_find_all_solutions(self):
        """Paralelní solver najde všechna řešení bez duplicit."""
        solver = ParallelSolver(self.hospital, worker_count=2)

        solutions = list(solver.find_solutions())

        self.assertEqual(len(solutions), 4)
        self.assertEqual(solver.solutions_found, 4)

        solution_keys = [
            tuple(
                (
                    assignment.shift.date,
                    assignment.shift.shift_type,
                    tuple(sorted(
                        doctor.id for doctor in assignment.doctors
                    ))
                )
                for assignment in solution.assignments
            )
            for solution in solutions
        ]

        self.assertEqual(len(solution_keys), len(set(solution_keys)))

    def test_solution_limit(self):
        """Paralelní solver respektuje maximální počet řešení."""
        solver = ParallelSolver(self.hospital, worker_count=2)

        solutions = list(solver.find_solutions(max_solutions=2))

        self.assertEqual(len(solutions), 2)
        self.assertEqual(solver.solutions_found, 2)

    def test_no_solution(self):
        """Solver nenajde řešení, pokud nejsou lékaři dostupní."""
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

        solver = ParallelSolver(
            hospital,
            [AvailabilityConstraint()],
            worker_count=2
        )

        solutions = list(solver.find_solutions())

        self.assertEqual(len(solutions), 0)
        self.assertEqual(solver.solutions_found, 0)

    def test_worker_count_must_be_positive(self):
        """Počet procesů musí být kladné celé číslo."""
        solver = ParallelSolver(self.hospital)

        with self.assertRaises(ValueError):
            solver.worker_count = 0

        with self.assertRaises(TypeError):
            solver.worker_count = 2.5

    def test_constraints_getter_returns_copy(self):
        """Změna vráceného seznamu nezmění interní omezení."""
        solver = ParallelSolver(self.hospital)

        returned_constraints = solver.constraints
        returned_constraints.append(AvailabilityConstraint())

        self.assertEqual(len(solver.constraints), 0)

    def test_empty_hospital_schedule(self):
        """Nemocnice bez směn vrátí prázdný rozvrh."""
        hospital = Hospital(
            "Testovací nemocnice",
            self.doctors,
            []
        )

        solver = ParallelSolver(hospital)

        solutions = list(solver.find_solutions())

        self.assertEqual(len(solutions), 1)
        self.assertEqual(len(solutions[0].assignments), 0)


if __name__ == "__main__":
    unittest.main()
