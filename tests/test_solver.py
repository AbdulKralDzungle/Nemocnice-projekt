import threading
import unittest

from constraints import RestConstraint
from models import Assignment, Doctor, Hospital, Schedule, Shift, ShiftType
from solver import Solver


class TestSolver(unittest.TestCase):

    def setUp(self):
        self.doctors = [
            Doctor(1, "Adam"),
            Doctor(2, "Barbora")
        ]

        self.shifts = [
            Shift("2027-01-04", ShiftType.DAY, 1),
            Shift("2027-01-04", ShiftType.NIGHT, 1)
        ]

        self.hospital = Hospital(
            "Testovací nemocnice",
            self.doctors,
            self.shifts
        )

        self.constraints = [
            RestConstraint(max_shifts_per_day=1)
        ]

    def test_find_solutions_from_initial_schedule(self):
        initial_assignment = Assignment(
            self.shifts[0],
            [self.doctors[0]]
        )

        initial_schedule = Schedule([initial_assignment])
        solver = Solver(self.hospital, self.constraints)

        solutions = list(
            solver.find_solutions(initial_schedule=initial_schedule)
        )

        self.assertEqual(len(solutions), 1)
        self.assertIs(
            solutions[0].assignments[0].doctors[0],
            self.doctors[0]
        )

    def test_stop_event_stops_search(self):
        stop_event = threading.Event()
        stop_event.set()

        solver = Solver(self.hospital, self.constraints)
        solutions = list(
            solver.find_solutions(stop_event=stop_event)
        )

        self.assertEqual(solutions, [])

    def test_resume_event_pauses_and_resumes_search(self):
        resume_event = threading.Event()
        resume_event.set()
        stop_event = threading.Event()

        first_solution_found = threading.Event()
        search_finished = threading.Event()
        solutions = []

        solver = Solver(self.hospital, self.constraints)

        def run_search():
            for solution in solver.find_solutions(
                resume_event=resume_event,
                stop_event=stop_event
            ):
                solutions.append(solution)

                if len(solutions) == 1:
                    resume_event.clear()
                    first_solution_found.set()

            search_finished.set()

        search_thread = threading.Thread(target=run_search)
        search_thread.start()

        self.assertTrue(first_solution_found.wait(2))
        self.assertFalse(search_finished.wait(0.2))

        resume_event.set()
        search_thread.join(2)

        self.assertFalse(search_thread.is_alive())
        self.assertTrue(search_finished.is_set())
        self.assertEqual(len(solutions), 2)

    def test_invalid_control_events_are_rejected(self):
        solver = Solver(self.hospital, self.constraints)

        with self.assertRaises(TypeError):
            solver.find_solutions(resume_event=object())

        with self.assertRaises(TypeError):
            solver.find_solutions(stop_event=object())

    def test_invalid_initial_schedule_is_rejected(self):
        solver = Solver(self.hospital, self.constraints)

        with self.assertRaises(TypeError):
            solver.find_solutions(initial_schedule=object())


if __name__ == "__main__":
    unittest.main()
