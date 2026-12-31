import os
import tempfile
import time
import unittest

from controller import SchedulerController
from logger import AppLogger
from models import (
    Doctor,
    Hospital,
    RunStatus,
    Schedule,
    SearchConfig,
    SearchMode,
    Shift,
    ShiftType
)


class FakeParallelSolver:

    def __init__(
        self,
        hospital,
        constraints,
        worker_count,
        logger,
        solution_count=3
    ):
        self.solution_count = solution_count
        self._worker_statuses = {}

    @property
    def worker_statuses(self):
        return dict(self._worker_statuses)

    def find_solutions(
        self,
        max_solutions=None,
        resume_event=None,
        stop_event=None
    ):
        self._worker_statuses = {1: "RUNNING"}
        yielded = 0

        while not stop_event.is_set():
            if not resume_event.wait(0.01):
                continue

            if stop_event.is_set():
                break

            if max_solutions is not None and yielded >= max_solutions:
                break

            if (
                self.solution_count is not None
                and yielded >= self.solution_count
            ):
                break

            time.sleep(0.01)

            if stop_event.is_set():
                break

            yielded += 1
            yield Schedule()

        self._worker_statuses = {1: "FINISHED"}


class TestSchedulerController(SchedulerController):

    def _create_solver(self):
        solution_count = None

        if self.config.mode != SearchMode.TIMEOUT:
            solution_count = 3

        return FakeParallelSolver(
            self.hospital,
            self.constraints,
            self.config.worker_count,
            self.logger,
            solution_count
        )


class ContinuousSchedulerController(SchedulerController):

    def _create_solver(self):
        return FakeParallelSolver(
            self.hospital,
            self.constraints,
            self.config.worker_count,
            self.logger,
            solution_count=None
        )


class TestController(unittest.TestCase):

    def setUp(self):
        doctors = [
            Doctor(1, "Testovací lékař")
        ]

        shifts = [
            Shift("2027-01-04", ShiftType.DAY, 1)
        ]

        self.hospital = Hospital(
            "Testovací nemocnice",
            doctors,
            shifts
        )

        self.config = SearchConfig(
            SearchMode.UNLIMITED,
            1
        )

    def test_controller_does_not_start_automatically(self):
        controller = TestSchedulerController(
            self.hospital,
            self.config
        )

        self.assertEqual(controller.status, RunStatus.IDLE)
        self.assertEqual(controller.get_solution_count(), 0)
        self.assertEqual(controller.get_results(), [])

    def test_start_search_and_collect_results(self):
        controller = TestSchedulerController(
            self.hospital,
            self.config
        )

        controller.start()
        self.assertTrue(controller.wait(2))

        self.assertEqual(controller.status, RunStatus.COMPLETED)
        self.assertEqual(controller.get_solution_count(), 3)
        self.assertEqual(len(controller.get_results()), 3)
        self.assertEqual(
            controller.termination_reason,
            "SEARCH_EXHAUSTED"
        )

    def test_limit_mode(self):
        config = SearchConfig(
            SearchMode.LIMIT,
            1,
            solution_limit=2
        )

        controller = TestSchedulerController(
            self.hospital,
            config
        )

        controller.start()
        self.assertTrue(controller.wait(2))

        self.assertEqual(controller.status, RunStatus.COMPLETED)
        self.assertEqual(controller.get_solution_count(), 2)
        self.assertEqual(
            controller.termination_reason,
            "SOLUTION_LIMIT_REACHED"
        )

    def test_pause_and_resume(self):
        controller = TestSchedulerController(
            self.hospital,
            self.config
        )

        controller.start()
        controller.pause()

        self.assertEqual(controller.status, RunStatus.PAUSED)
        self.assertFalse(controller.wait(0.05))

        controller.resume()
        self.assertTrue(controller.wait(2))

        self.assertEqual(controller.status, RunStatus.COMPLETED)
        self.assertEqual(controller.get_solution_count(), 3)

    def test_elapsed_time_does_not_increase_while_paused(self):
        controller = ContinuousSchedulerController(
            self.hospital,
            self.config
        )

        controller.start()
        time.sleep(0.06)
        controller.pause()
        paused_elapsed = controller.elapsed_seconds

        time.sleep(0.15)

        self.assertAlmostEqual(
            controller.elapsed_seconds,
            paused_elapsed,
            delta=0.02
        )

        controller.resume()
        time.sleep(0.06)

        self.assertGreater(controller.elapsed_seconds, paused_elapsed)

        controller.stop()
        self.assertTrue(controller.wait(2))

    def test_stop_while_paused(self):
        controller = TestSchedulerController(
            self.hospital,
            self.config
        )

        controller.start()
        controller.pause()
        controller.stop()

        self.assertEqual(controller.status, RunStatus.STOPPED)
        self.assertEqual(
            controller.termination_reason,
            "USER_STOPPED"
        )
        self.assertTrue(controller.wait(1))

    def test_restart_starts_new_search(self):
        controller = TestSchedulerController(
            self.hospital,
            self.config
        )

        controller.start()
        self.assertTrue(controller.wait(2))
        self.assertEqual(controller.get_solution_count(), 3)

        controller.restart()
        self.assertTrue(controller.wait(2))

        self.assertEqual(controller.status, RunStatus.COMPLETED)
        self.assertEqual(controller.get_solution_count(), 3)
        self.assertEqual(len(controller.get_results()), 3)

    def test_timeout_mode(self):
        config = SearchConfig(
            SearchMode.TIMEOUT,
            1,
            timeout_seconds=0.1
        )

        controller = TestSchedulerController(
            self.hospital,
            config
        )

        controller.start()
        self.assertTrue(controller.wait(2))

        self.assertEqual(controller.status, RunStatus.STOPPED)
        self.assertEqual(
            controller.termination_reason,
            "TIMEOUT_REACHED"
        )

    def test_timeout_does_not_include_paused_time(self):
        config = SearchConfig(
            SearchMode.TIMEOUT,
            1,
            timeout_seconds=0.2
        )

        controller = TestSchedulerController(
            self.hospital,
            config
        )

        controller.start()
        time.sleep(0.07)
        controller.pause()
        paused_elapsed = controller.elapsed_seconds

        time.sleep(0.25)

        self.assertEqual(controller.status, RunStatus.PAUSED)
        self.assertFalse(controller.wait(0.01))
        self.assertAlmostEqual(
            controller.elapsed_seconds,
            paused_elapsed,
            delta=0.02
        )

        controller.resume()
        self.assertTrue(controller.wait(2))

        self.assertEqual(controller.status, RunStatus.STOPPED)
        self.assertEqual(
            controller.termination_reason,
            "TIMEOUT_REACHED"
        )

    def test_result_list_is_a_copy(self):
        controller = TestSchedulerController(
            self.hospital,
            self.config
        )

        controller.start()
        self.assertTrue(controller.wait(2))

        results = controller.get_results()
        results.clear()

        self.assertEqual(controller.get_solution_count(), 3)
        self.assertEqual(len(controller.get_results()), 3)

    def test_get_status_contains_runtime_information(self):
        controller = TestSchedulerController(
            self.hospital,
            self.config
        )

        controller.start()
        self.assertTrue(controller.wait(2))

        status = controller.get_status()

        self.assertEqual(status["status"], "COMPLETED")
        self.assertEqual(status["solutions_found"], 3)
        self.assertIn("workers", status)
        self.assertGreaterEqual(status["elapsed_seconds"], 0)

    def test_invalid_inputs_are_rejected(self):
        with self.assertRaises(TypeError):
            TestSchedulerController(object(), self.config)

        with self.assertRaises(TypeError):
            TestSchedulerController(self.hospital, object())

        with self.assertRaises(TypeError):
            TestSchedulerController(
                self.hospital,
                self.config,
                constraints=[object()]
            )

    def test_invalid_state_transitions_are_rejected(self):
        controller = TestSchedulerController(
            self.hospital,
            self.config
        )

        with self.assertRaises(RuntimeError):
            controller.pause()

        with self.assertRaises(RuntimeError):
            controller.resume()

    def test_logger_records_controller_events(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            log_path = os.path.join(
                temporary_directory,
                "controller.log"
            )

            logger = AppLogger(log_path)

            controller = TestSchedulerController(
                self.hospital,
                self.config,
                logger=logger
            )

            controller.start()
            self.assertTrue(controller.wait(2))

            with open(log_path, "r", encoding="utf-8") as file:
                content = file.read()

            self.assertIn("Výpočet byl zahájen", content)
            self.assertIn("Výpočet ukončen", content)


if __name__ == "__main__":
    unittest.main()
