import unittest

from models import Doctor, Shift, ShiftType, Hospital
from constraints import (
    AvailabilityConstraint,
    QualificationConstraint,
    WorkloadConstraint,
    RestConstraint,
    RelationshipConstraint
)
from solver import Solver


class TestIntegration(unittest.TestCase):
    """Integrační testy spolupráce tříd projektu."""

    def test_v01_two_doctors_two_days(self):
        """Dva lékaři obsadí denní a noční směny bez dvojité směny v jednom dni."""
        doctors = [
            Doctor(1, "Adam"),
            Doctor(2, "Barbora")
        ]

        shifts = [
            Shift("2026-01-05", ShiftType.DAY, 1),
            Shift("2026-01-05", ShiftType.NIGHT, 1),
            Shift("2026-01-06", ShiftType.DAY, 1),
            Shift("2026-01-06", ShiftType.NIGHT, 1)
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
            RelationshipConstraint()
        ]

        solver = Solver(hospital, constraints)
        solutions = list(solver.find_solutions())

        self.assertEqual(len(solutions), 4)

        for solution in solutions:
            self.assertTrue(solution.is_complete(hospital))

            for shift in shifts:
                assigned_doctors = solution.get_doctor_assignments(
                    next(
                        doctor for doctor in doctors
                        if doctor.id == 1
                    )
                )

            for day in ("2026-01-05", "2026-01-06"):
                doctors_working_that_day = []

                for assignment in solution.assignments:
                    if assignment.shift.date == day:
                        for doctor in assignment.doctors:
                            doctors_working_that_day.append(doctor.id)

                self.assertEqual(
                    len(doctors_working_that_day),
                    len(set(doctors_working_that_day))
                )

    def test_constraints_work_together(self):
        """Solver vybere tým splňující všechna zadaná omezení."""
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

        solver = Solver(hospital, constraints)
        solutions = list(solver.find_solutions())

        self.assertEqual(len(solutions), 1)

        solution = solutions[0]

        self.assertTrue(solution.is_complete(hospital))
        self.assertEqual(len(solution.assignments), 1)

        assigned_ids = {
            doctor.id
            for doctor in solution.assignments[0].doctors
        }

        self.assertEqual(assigned_ids, {1, 2})


if __name__ == "__main__":
    unittest.main()
