import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from cli import CLI
from models import Assignment, Doctor, Hospital, Schedule, Shift, ShiftType


class FakeController:

    def __init__(self, hospital, results=None):
        self.hospital = hospital
        self.calls = []
        self.results = results if results is not None else []

        self.status = {
            "status": "RUNNING",
            "solutions_found": 1,
            "workers": {1: "RUNNING"},
            "elapsed_seconds": 1.25,
            "termination_reason": None
        }

    def start(self):
        self.calls.append("start")

    def pause(self):
        self.calls.append("pause")

    def resume(self):
        self.calls.append("resume")

    def restart(self):
        self.calls.append("restart")

    def stop(self):
        self.calls.append("stop")

    def get_status(self):
        return self.status

    def get_results(self):
        return list(self.results)

    def get_solution_count(self):
        return len(self.results)


class TestCLI(unittest.TestCase):

    def setUp(self):
        self.doctor = Doctor(1, "Adam")
        self.shift = Shift("2027-01-04", ShiftType.DAY, 1)

        self.hospital = Hospital(
            "Testovací nemocnice",
            [self.doctor],
            [self.shift]
        )

        self.schedule = Schedule([
            Assignment(self.shift, [self.doctor])
        ])

        self.controller = FakeController(
            self.hospital,
            [self.schedule, Schedule()]
        )

        self.cli = CLI(self.controller)

    def test_controller_validation(self):
        with self.assertRaises(TypeError):
            CLI(object())

    def test_commands_call_controller_methods(self):
        for command in ("start", "pause", "resume", "restart", "stop"):
            self.assertTrue(self.cli.handle_command(command))

        self.assertEqual(
            self.controller.calls,
            ["start", "pause", "resume", "restart", "stop"]
        )

    def test_numeric_commands_are_supported(self):
        self.cli.handle_command("1")
        self.cli.handle_command("2")
        self.cli.handle_command("3")

        self.assertEqual(
            self.controller.calls,
            ["start", "pause", "resume"]
        )

    def test_unknown_command_does_not_stop_cli(self):
        output = io.StringIO()

        with redirect_stdout(output):
            result = self.cli.handle_command("unknown")

        self.assertTrue(result)
        self.assertIn("Neznámý příkaz", output.getvalue())

    def test_progress_output(self):
        output = io.StringIO()

        with redirect_stdout(output):
            self.cli.show_progress()

        self.assertIn("RUNNING", output.getvalue())
        self.assertIn("Nalezená řešení: 1", output.getvalue())
        self.assertIn("1.2 s", output.getvalue())

    def test_worker_output(self):
        output = io.StringIO()

        with redirect_stdout(output):
            self.cli.show_workers()

        self.assertIn("Worker 1: RUNNING", output.getvalue())

    def test_results_output(self):
        output = io.StringIO()

        with redirect_stdout(output):
            self.cli.show_results()

        content = output.getvalue()

        self.assertIn("PLATNÝ", content)
        self.assertIn("NEÚPLNÝ", content)
        self.assertIn("Adam", content)
        self.assertIn("2027-01-04", content)
        self.assertIn("Celkem rozvrhů: 2", content)

    def test_results_output_when_empty(self):
        controller = FakeController(self.hospital)
        cli = CLI(controller)
        output = io.StringIO()

        with redirect_stdout(output):
            cli.show_results()

        self.assertIn("Zatím nebylo nalezeno", output.getvalue())

    def test_exit_stops_controller(self):
        output = io.StringIO()

        with redirect_stdout(output):
            result = self.cli.handle_command("exit")

        self.assertFalse(result)
        self.assertEqual(self.controller.calls, ["stop"])

    def test_run_reads_commands_until_exit(self):
        output = io.StringIO()

        with patch("builtins.input", side_effect=["start", "exit"]):
            with redirect_stdout(output):
                self.cli.run()

        self.assertEqual(self.controller.calls, ["start", "stop"])

    def test_invalid_command_type(self):
        with self.assertRaises(TypeError):
            self.cli.handle_command(10)


if __name__ == "__main__":
    unittest.main()
