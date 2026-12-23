
import unittest

from models import (
    Doctor,
    Shift,
    Assignment,
    Schedule,
    Hospital,
    ShiftType
)

from constraints import (
    AvailabilityConstraint,
    QualificationConstraint,
    WorkloadConstraint,
    RestConstraint,
    RelationshipConstraint
)


class TestAvailabilityConstraint(unittest.TestCase):

    def test_unavailable_day(self):
        doctor = Doctor(
            1,
            "Adam",
            unavailable_days={"2026-12-28"}
        )

        shift = Shift("2026-12-28", ShiftType.DAY, 1)
        assignment = Assignment(shift, [doctor])
        hospital = Hospital("Test", [doctor], [shift])

        constraint = AvailabilityConstraint()

        self.assertFalse(
            constraint.is_valid(Schedule(), assignment, hospital)
        )

    def test_date_shift_restriction(self):
        doctor = Doctor(1, "Adam")

        shift = Shift("2026-12-28", ShiftType.NIGHT, 1)
        assignment = Assignment(shift, [doctor])
        hospital = Hospital("Test", [doctor], [shift])

        constraint = AvailabilityConstraint({
            (1, "2026-12-28"): {ShiftType.DAY}
        })

        self.assertFalse(
            constraint.is_valid(Schedule(), assignment, hospital)
        )


class TestQualificationConstraint(unittest.TestCase):

    def test_missing_qualification(self):
        doctor = Doctor(1, "Adam")

        shift = Shift(
            "2026-12-28",
            ShiftType.DAY,
            1,
            {"chirurgie"}
        )

        assignment = Assignment(shift, [doctor])
        hospital = Hospital("Test", [doctor], [shift])

        constraint = QualificationConstraint()

        self.assertFalse(
            constraint.is_valid(Schedule(), assignment, hospital)
        )

    def test_required_qualification(self):
        doctor = Doctor(
            1,
            "Adam",
            qualifications={"chirurgie"}
        )

        shift = Shift(
            "2026-12-28",
            ShiftType.DAY,
            1,
            {"chirurgie"}
        )

        assignment = Assignment(shift, [doctor])
        hospital = Hospital("Test", [doctor], [shift])

        constraint = QualificationConstraint()

        self.assertTrue(
            constraint.is_valid(Schedule(), assignment, hospital)
        )


class TestWorkloadConstraint(unittest.TestCase):

    def test_maximum_shifts(self):
        doctor = Doctor(1, "Adam", max_shifts=1)

        first_shift = Shift(
            "2026-12-28",
            ShiftType.DAY,
            1
        )

        second_shift = Shift(
            "2026-12-29",
            ShiftType.DAY,
            1
        )

        first_assignment = Assignment(first_shift, [doctor])
        second_assignment = Assignment(second_shift, [doctor])

        hospital = Hospital(
            "Test",
            [doctor],
            [first_shift, second_shift]
        )

        schedule = Schedule([first_assignment])
        constraint = WorkloadConstraint()

        self.assertFalse(
            constraint.is_valid(
                schedule,
                second_assignment,
                hospital
            )
        )

    def test_minimum_shifts(self):
        doctor = Doctor(1, "Adam", min_shifts=2)

        first_shift = Shift(
            "2026-12-28",
            ShiftType.DAY,
            1
        )

        second_shift = Shift(
            "2026-12-29",
            ShiftType.DAY,
            1
        )

        first_assignment = Assignment(first_shift, [doctor])
        second_assignment = Assignment(second_shift, [doctor])

        hospital = Hospital(
            "Test",
            [doctor],
            [first_shift, second_shift]
        )

        constraint = WorkloadConstraint()

        incomplete_schedule = Schedule([first_assignment])
        complete_schedule = Schedule([
            first_assignment,
            second_assignment
        ])

        self.assertFalse(
            constraint.is_complete(incomplete_schedule, hospital)
        )

        self.assertTrue(
            constraint.is_complete(complete_schedule, hospital)
        )


class TestRestConstraint(unittest.TestCase):

    def test_night_before_day(self):
        doctor = Doctor(1, "Adam")

        night_shift = Shift(
            "2026-12-28",
            ShiftType.NIGHT,
            1
        )

        day_shift = Shift(
            "2026-12-29",
            ShiftType.DAY,
            1
        )

        night_assignment = Assignment(night_shift, [doctor])
        day_assignment = Assignment(day_shift, [doctor])

        hospital = Hospital(
            "Test",
            [doctor],
            [night_shift, day_shift]
        )

        schedule = Schedule([night_assignment])

        constraint = RestConstraint(
            prevent_night_to_day=True
        )

        self.assertFalse(
            constraint.is_valid(
                schedule,
                day_assignment,
                hospital
            )
        )

    def test_consecutive_work_days(self):
        doctor = Doctor(1, "Adam")

        shifts = [
            Shift("2026-12-28", ShiftType.DAY, 1),
            Shift("2026-12-29", ShiftType.DAY, 1),
            Shift("2026-12-30", ShiftType.DAY, 1)
        ]

        assignments = [
            Assignment(shift, [doctor])
            for shift in shifts
        ]

        hospital = Hospital("Test", [doctor], shifts)
        schedule = Schedule(assignments[:2])

        constraint = RestConstraint(
            max_consecutive_work_days={1: 2}
        )

        self.assertFalse(
            constraint.is_valid(
                schedule,
                assignments[2],
                hospital
            )
        )


class TestRelationshipConstraint(unittest.TestCase):

    def test_required_partner(self):
        david = Doctor(1, "David")
        adam = Doctor(2, "Adam")
        barbora = Doctor(3, "Barbora")

        shift = Shift(
            "2026-12-28",
            ShiftType.DAY,
            2
        )

        hospital = Hospital(
            "Test",
            [david, adam, barbora],
            [shift]
        )

        invalid_assignment = Assignment(
            shift,
            [david, barbora]
        )

        valid_assignment = Assignment(
            shift,
            [david, adam]
        )

        constraint = RelationshipConstraint(
            required_partners={
                1: {2}
            }
        )

        self.assertFalse(
            constraint.is_valid(
                Schedule(),
                invalid_assignment,
                hospital
            )
        )

        self.assertTrue(
            constraint.is_valid(
                Schedule(),
                valid_assignment,
                hospital
            )
        )

    def test_forbidden_pair(self):
        adam = Doctor(1, "Adam")
        barbora = Doctor(2, "Barbora")

        shift = Shift(
            "2026-12-28",
            ShiftType.DAY,
            2
        )

        assignment = Assignment(
            shift,
            [adam, barbora]
        )

        hospital = Hospital(
            "Test",
            [adam, barbora],
            [shift]
        )

        constraint = RelationshipConstraint(
            forbidden_pairs={(1, 2)}
        )

        self.assertFalse(
            constraint.is_valid(
                Schedule(),
                assignment,
                hospital
            )
        )


if __name__ == "__main__":
    unittest.main()

