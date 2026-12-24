import unittest

from models import Doctor, Shift, ShiftType, Hospital
from constraints import (
    AvailabilityConstraint,
    QualificationConstraint,
    WorkloadConstraint,
    RestConstraint,
    RelationshipConstraint
)
from parallel import ParallelSolver


class TestIntegration(unittest.TestCase):
    """Testy spolupráce tříd projektu."""

    def test_solver_with_all_constraints(self):
        """Všechny třídy spolupracují při hledání platného rozvrhu."""
        doctors = [
            Doctor(
                1,
                "Adam",
                qualifications={"surgeon"},
                max_shifts=1,
                min_shifts=1
            ),
            Doctor(
                2,
                "Barbora",
                qualifications={"nurse"},
                max_shifts=1,
                min_shifts=1
            ),
            Doctor(
                3,
                "Cyril",
                qualifications={"surgeon", "nurse"},
                max_shifts=1
            ),
            Doctor(
                4,
                "David",
                qualifications={"surgeon", "nurse"},
                unavailable_days={"2026-01-05"},
                max_shifts=1
            )
        ]

        shifts = [
            Shift(
                "2026-01-05",
                ShiftType.DAY,
                2,
                required_qualifications={"surgeon", "nurse"}
            )
        ]

        hospital = Hospital(
            "Testovací nemocnice",
            doctors,
            shifts
        )

        constraints = [
            AvailabilityConstraint(),
            QualificationConstraint(),
            WorkloadConstraint(),
            RestConstraint(max_shifts_per_day=1),
            RelationshipConstraint(
                required_partners={
                    1: {2},
                    2: {1}
                }
            )
        ]

        solver = ParallelSolver(
            hospital,
            constraints,
            worker_count=2
        )

        solutions = list(solver.find_solutions())

        self.assertEqual(len(solutions), 1)

        solution = solutions[0]

        self.assertTrue(solution.is_complete(hospital))

        assigned_ids = {
            doctor.id
            for doctor in solution.assignments[0].doctors
        }

        self.assertEqual(assigned_ids, {1, 2})

        self.assertIs(solution.assignments[0].shift, shifts[0])

        for doctor in solution.assignments[0].doctors:
            self.assertIn(doctor, doctors)


if __name__ == "__main__":
    unittest.main()
