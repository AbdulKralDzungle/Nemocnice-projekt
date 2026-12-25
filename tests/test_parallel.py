import unittest

from constraints import RestConstraint
from models import Doctor, Hospital, Shift, ShiftType
from parallel import ParallelSolver
from solver import Solver


class TestParallelSolver(unittest.TestCase):

    def setUp(self):
        self.doctors = [
            Doctor(1, "Adam"),
            Doctor(2, "Barbora")
        ]

        self.shifts = [
            Shift("2026-01-05", ShiftType.DAY, 1),
            Shift("2026-01-05", ShiftType.NIGHT, 1),
            Shift("2026-01-06", ShiftType.DAY, 1),
            Shift("2026-01-06", ShiftType.NIGHT, 1)
        ]

        self.hospital = Hospital(
            "Testovací nemocnice",
            self.doctors,
            self.shifts
        )

        self.constraints = [
            RestConstraint(max_shifts_per_day=1)
        ]

    def _schedule_signature(self, schedule):
        return tuple(
            (
                assignment.shift.date,
                assignment.shift.shift_type,
                tuple(sorted(
                    doctor.id for doctor in assignment.doctors
                ))
            )
            for assignment in schedule.assignments
        )

    def test_inherits_from_solver(self):
        solver = ParallelSolver(
            self.hospital,
            self.constraints,
            worker_count=2
        )

        self.assertIsInstance(solver, Solver)
        self.assertIs(solver.hospital, self.hospital)

        solver.solutions_found = 3

        self.assertEqual(solver.solutions_found, 3)

    def test_rejects_invalid_worker_count(self):
        solver = ParallelSolver(
            self.hospital,
            self.constraints,
            worker_count=2
        )

        with self.assertRaises(ValueError):
            solver.worker_count = 0

        with self.assertRaises(TypeError):
            solver.worker_count = 1.5

    def test_parallel_results_match_sequential_results(self):
        sequential_solver = Solver(
            self.hospital,
            self.constraints
        )

        parallel_solver = ParallelSolver(
            self.hospital,
            self.constraints,
            worker_count=2
        )

        sequential_results = {
            self._schedule_signature(solution)
            for solution in sequential_solver.find_solutions()
        }

        parallel_results = [
            self._schedule_signature(solution)
            for solution in parallel_solver.find_solutions()
        ]

        self.assertEqual(len(parallel_results), 4)
        self.assertEqual(
            len(parallel_results),
            len(set(parallel_results))
        )
        self.assertEqual(
            set(parallel_results),
            sequential_results
        )
        self.assertEqual(parallel_solver.solutions_found, 4)

    def test_solution_limit(self):
        solver = ParallelSolver(
            self.hospital,
            self.constraints,
            worker_count=2
        )

        solutions = list(
            solver.find_solutions(max_solutions=2)
        )

        self.assertEqual(len(solutions), 2)
        self.assertEqual(solver.solutions_found, 2)

    def test_empty_hospital_returns_empty_schedule(self):
        hospital = Hospital(
            "Prázdná nemocnice",
            self.doctors,
            []
        )

        solver = ParallelSolver(
            hospital,
            constraints=[],
            worker_count=2
        )

        solutions = list(solver.find_solutions())

        self.assertEqual(len(solutions), 1)
        self.assertEqual(solutions[0].assignments, [])


if __name__ == "__main__":
    unittest.main()
