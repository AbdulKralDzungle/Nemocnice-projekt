import os
import unittest
from datetime import date, timedelta

from config import load_planning_start_date, load_scenarios
from constraints import (
    AvailabilityConstraint,
    QualificationConstraint,
    RelationshipConstraint,
    RestConstraint,
    WorkloadConstraint
)
from models import Assignment, Schedule, ShiftType
from scenarios import create_scenario
from solver import Solver


DATA_DIRECTORY = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "data"
)


class TestScenarios(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.scenarios_data = load_scenarios(
            os.path.join(DATA_DIRECTORY, "scenarios.json")
        )
        cls.start_date = load_planning_start_date(
            os.path.join(DATA_DIRECTORY, "settings.json")
        )

    def create(self, code):
        return create_scenario(code, self.scenarios_data, self.start_date)

    def get_date(self, offset):
        start = date.fromisoformat(self.start_date)
        return (start + timedelta(days=offset)).isoformat()

    def get_constraint(self, constraints, constraint_type):
        return next(
            item for item in constraints
            if isinstance(item, constraint_type)
        )

    def test_scenario_sizes(self):
        expected_sizes = {
            "V01": (2, 4),
            "VT2": (5, 14),
            "VU3": (8, 14),
            "O4V": (10, 56),
            "R5X": (6, 14)
        }

        for code, expected in expected_sizes.items():
            with self.subTest(scenario=code):
                hospital, constraints = self.create(code)
                self.assertEqual(
                    (len(hospital.doctors), len(hospital.shifts)),
                    expected
                )

    def test_v01_has_four_valid_schedules(self):
        hospital, constraints = self.create("V01")
        solutions = list(Solver(hospital, constraints).find_solutions())

        self.assertEqual(len(solutions), 4)

    def test_vt2_availability_and_workload(self):
        hospital, constraints = self.create("VT2")
        doctors = {doctor.name: doctor for doctor in hospital.doctors}

        self.assertEqual(
            doctors["Adam"].unavailable_days,
            {self.get_date(0), self.get_date(2)}
        )
        self.assertEqual(
            doctors["Barbora"].unavailable_days,
            {self.get_date(5), self.get_date(6)}
        )
        self.assertEqual(
            doctors["Cyril"].allowed_shift_types,
            {ShiftType.NIGHT}
        )
        self.assertEqual(doctors["David"].min_shifts, 2)
        self.assertEqual(doctors["Eva"].max_shifts, 3)

        rest = self.get_constraint(constraints, RestConstraint)
        self.assertTrue(rest.prevent_night_to_day)
        self.assertEqual(rest.max_shifts_per_day, 1)

    def test_vu3_qualifications_and_relationships(self):
        hospital, constraints = self.create("VU3")
        doctors = {doctor.name: doctor for doctor in hospital.doctors}

        self.assertEqual(
            doctors["Eva"].unavailable_days,
            {self.get_date(1), self.get_date(3)}
        )
        self.assertEqual(
            doctors["Filip"].unavailable_days,
            {self.get_date(5), self.get_date(6)}
        )
        self.assertEqual(
            doctors["Hana"].allowed_shift_types,
            {ShiftType.DAY}
        )
        self.assertTrue(all(
            shift.required_qualifications == {"surgeon"}
            for shift in hospital.shifts
        ))
        self.assertIsNotNone(
            self.get_constraint(constraints, QualificationConstraint)
        )

        relationships = self.get_constraint(
            constraints,
            RelationshipConstraint
        )
        self.assertEqual(relationships.required_partners, {4: {1, 7}})
        self.assertEqual(relationships.forbidden_pairs, {(2, 3)})

        rest = self.get_constraint(constraints, RestConstraint)
        self.assertEqual(rest.max_consecutive_night_shifts, {7: 1})

    def test_o4v_rules(self):
        hospital, constraints = self.create("O4V")
        doctors = {doctor.name: doctor for doctor in hospital.doctors}

        self.assertEqual(
            doctors["Adam"].unavailable_days,
            {self.get_date(offset) for offset in range(7, 14)}
        )
        self.assertEqual(
            doctors["Barbora"].unavailable_days,
            {self.get_date(0), self.get_date(7), self.get_date(14)}
        )
        self.assertNotIn(
            self.get_date(21),
            doctors["Barbora"].unavailable_days
        )
        self.assertEqual(doctors["David"].max_shifts, 8)
        self.assertEqual(
            doctors["Hana"].allowed_shift_types,
            {ShiftType.DAY}
        )
        self.assertEqual(
            doctors["Ivan"].preferred_shifts,
            {ShiftType.NIGHT}
        )
        self.assertEqual(
            doctors["Jana"].preferred_shifts,
            {ShiftType.DAY}
        )

        availability = self.get_constraint(
            constraints,
            AvailabilityConstraint
        )
        self.assertEqual(
            availability.date_shift_restrictions[
                (3, self.get_date(0))
            ],
            {ShiftType.DAY}
        )
        self.assertNotIn(
            (3, self.get_date(14)),
            availability.date_shift_restrictions
        )

        workload = self.get_constraint(constraints, WorkloadConstraint)
        self.assertEqual(workload.weekly_min_day_shifts, {8: 1})

        rest = self.get_constraint(constraints, RestConstraint)
        self.assertEqual(rest.max_consecutive_work_days, {7: 3})

        relationships = self.get_constraint(
            constraints,
            RelationshipConstraint
        )
        self.assertEqual(relationships.weekend_only_pairs, {(5, 6)})

    def test_r5x_friday_cannot_be_filled(self):
        hospital, constraints = self.create("R5X")
        doctors = {doctor.name: doctor for doctor in hospital.doctors}
        friday = self.get_date(4)

        available = [
            doctor for doctor in hospital.doctors
            if friday not in doctor.unavailable_days
        ]
        self.assertEqual(
            {doctor.name for doctor in available},
            {"Eva", "Filip"}
        )

        friday_shifts = [
            shift for shift in hospital.shifts
            if shift.date == friday
        ]
        rest = self.get_constraint(constraints, RestConstraint)

        first_assignment = Assignment(friday_shifts[0], available)
        second_assignment = Assignment(friday_shifts[1], available)
        partial_schedule = Schedule([first_assignment])

        self.assertFalse(
            rest.is_valid(partial_schedule, second_assignment, hospital)
        )

    def test_invalid_scenario_and_start_date_are_rejected(self):
        with self.assertRaises(ValueError):
            self.create("UNKNOWN")

        with self.assertRaises(ValueError):
            create_scenario(
                "VT2",
                self.scenarios_data,
                "not-a-date"
            )

        with self.assertRaises(ValueError):
            create_scenario(
                "VT2",
                self.scenarios_data,
                self.get_date(1)
            )


if __name__ == "__main__":
    unittest.main()
