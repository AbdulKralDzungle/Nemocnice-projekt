import multiprocessing
import os
import tempfile
import threading
import unittest

from constraints import RestConstraint
from logger import AppLogger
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
            Shift("2027-01-04", ShiftType.DAY, 1),
            Shift("2027-01-04", ShiftType.NIGHT, 1),
            Shift("2027-01-05", ShiftType.DAY, 1),
            Shift("2027-01-05", ShiftType.NIGHT, 1)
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
        self.assertEqual(solver.worker_count, 2)

    def test_worker_count_must_be_configured(self):
        with self.assertRaises(TypeError):
            ParallelSolver(self.hospital, self.constraints)

    def test_rejects_invalid_worker_count(self):
        with self.assertRaises(ValueError):
            ParallelSolver(
                self.hospital,
                self.constraints,
                worker_count=0
            )

        with self.assertRaises(TypeError):
            ParallelSolver(
                self.hospital,
                self.constraints,
                worker_count=1.5
            )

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
        self.assertEqual(set(parallel_results), sequential_results)
        self.assertEqual(parallel_solver.solutions_found, 4)

    def test_solution_limit_is_global(self):
        solver = ParallelSolver(
            self.hospital,
            self.constraints,
            worker_count=2
        )

        solutions = list(solver.find_solutions(max_solutions=2))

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

    def test_stop_event_stops_workers(self):
        context = multiprocessing.get_context("spawn")
        stop_event = context.Event()
        stop_event.set()

        solver = ParallelSolver(
            self.hospital,
            self.constraints,
            worker_count=2
        )

        solutions = list(solver.find_solutions(stop_event=stop_event))

        self.assertEqual(solutions, [])
        self.assertEqual(solver.solutions_found, 0)

    def test_resume_event_pauses_and_resumes_workers(self):
        context = multiprocessing.get_context("spawn")
        resume_event = context.Event()
        stop_event = context.Event()
        results = []
        search_finished = threading.Event()

        solver = ParallelSolver(
            self.hospital,
            self.constraints,
            worker_count=2
        )

        def run_search():
            for solution in solver.find_solutions(
                resume_event=resume_event,
                stop_event=stop_event
            ):
                results.append(solution)

            search_finished.set()

        search_thread = threading.Thread(target=run_search)
        search_thread.start()

        self.assertFalse(search_finished.wait(0.5))
        self.assertEqual(results, [])
        self.assertEqual(set(solver.worker_statuses), {1, 2})
        self.assertTrue(
            all(status == "PAUSED" for status in solver.worker_statuses.values())
        )

        resume_event.set()
        search_thread.join(10)

        self.assertFalse(search_thread.is_alive())
        self.assertEqual(len(results), 4)
        self.assertTrue(
            all(
                status == "FINISHED"
                for status in solver.worker_statuses.values()
            )
        )

    def test_logger_is_shared_with_workers(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            log_path = os.path.join(temporary_directory, "test.log")
            logger = AppLogger(log_path)

            solver = ParallelSolver(
                self.hospital,
                self.constraints,
                worker_count=2,
                logger=logger
            )

            solutions = list(solver.find_solutions())

            self.assertEqual(len(solutions), 4)
            self.assertIsNotNone(logger.lock)

            with open(log_path, "r", encoding="utf-8") as file:
                log_content = file.read()

            self.assertIn("Proces spuštěn", log_content)
            self.assertIn("SOLUTION", log_content)

    def test_rejects_invalid_logger(self):
        with self.assertRaises(TypeError):
            ParallelSolver(
                self.hospital,
                self.constraints,
                worker_count=2,
                logger=object()
            )


if __name__ == "__main__":
    unittest.main()
