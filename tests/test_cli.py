
import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from cli import CLI, ConsoleView
from commands import Command
from models import Assignment, Doctor, Hospital, Schedule, Shift, ShiftType


class FakeController:
    def __init__(self, hospital, constraints=None, results=None):
        self.hospital = hospital
        self.constraints = constraints if constraints is not None else []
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
        doctor = Doctor(1, "Adam")
        shift = Shift("2027-01-04", ShiftType.DAY, 1)

        self.hospital = Hospital(
            "Testovací nemocnice",
            [doctor],
            [shift],
            planning_days=1
        )

        self.schedule = Schedule([
            Assignment(shift, [doctor])
        ])

        self.controller = FakeController(
            self.hospital,
            constraints=[],
            results=[self.schedule]
        )

        self.view = ConsoleView()
        self.cli = CLI(self.controller, self.view)

    def test_commands_are_command_objects(self):
        for command_number in map(str, range(11)):
            self.assertIsInstance(
                self.cli.commands[command_number],
                Command
            )

    def test_action_commands_call_controller(self):
        for command in ("1", "2", "3", "4", "5"):
            self.assertTrue(self.cli.handle_command(command))

        self.assertEqual(
            self.controller.calls,
            ["start", "pause", "resume", "restart", "stop"]
        )

    def test_text_alias_calls_same_command(self):
        self.cli.handle_command("start")

        self.assertEqual(self.controller.calls, ["start"])
        self.assertIs(
            self.cli.commands["start"],
            self.cli.commands["1"]
        )

    def test_export_alias_calls_same_command(self):
        self.assertIs(
            self.cli.commands["export"],
            self.cli.commands["10"]
        )

    def test_export_command_displays_output_path(self):
        output = io.StringIO()
        output_path = "/tmp/results.json"

        with patch(
            "commands.export_schedules",
            return_value=output_path
        ) as export_schedules:
            with redirect_stdout(output):
                result = self.cli.handle_command("10")

        export_schedules.assert_called_once_with(
            [self.schedule],
            self.hospital
        )
        self.assertTrue(result)
        self.assertIn(output_path, output.getvalue())

    def test_progress_command_displays_status(self):
        output = io.StringIO()

        with redirect_stdout(output):
            self.cli.handle_command("6")

        content = output.getvalue()

        self.assertIn("RUNNING", content)
        self.assertIn("Nalezená řešení: 1", content)
        self.assertIn("1.2 s", content)

    def test_workers_command_displays_workers(self):
        output = io.StringIO()

        with redirect_stdout(output):
            self.cli.handle_command("8")

        self.assertIn("Worker 1: RUNNING", output.getvalue())

    def test_results_command_displays_results(self):
        output = io.StringIO()

        with redirect_stdout(output):
            self.cli.handle_command("7")

        content = output.getvalue()

        self.assertIn("Rozvrh 1: PLATNÝ", content)
        self.assertIn("2027-01-04", content)
        self.assertIn("Adam", content)
        self.assertIn("Platné rozvrhy: 1", content)

    def test_results_command_handles_empty_results(self):
        self.controller.results = []
        output = io.StringIO()

        with redirect_stdout(output):
            self.cli.handle_command("7")

        self.assertIn(
            "Zatím nebylo nalezeno",
            output.getvalue()
        )

    def test_main_menu_command_stops_controller(self):
        output = io.StringIO()

        with redirect_stdout(output):
            result = self.cli.handle_command("9")

        self.assertFalse(result)
        self.assertEqual(self.controller.calls, ["stop"])
        self.assertIn("Návrat do hlavního menu", output.getvalue())

    def test_exit_command_stops_controller(self):
        output = io.StringIO()

        with redirect_stdout(output):
            result = self.cli.handle_command("0")

        self.assertFalse(result)
        self.assertEqual(self.controller.calls, ["stop"])

    def test_unknown_command_does_not_stop_cli(self):
        output = io.StringIO()

        with redirect_stdout(output):
            result = self.cli.handle_command("unknown")

        self.assertTrue(result)
        self.assertIn("Neznámý příkaz", output.getvalue())

    def test_empty_command_does_not_print_error(self):
        output = io.StringIO()

        with redirect_stdout(output):
            result = self.cli.handle_command("  ")

        self.assertTrue(result)
        self.assertEqual(output.getvalue(), "")

    def test_command_is_normalized(self):
        self.assertTrue(self.cli.handle_command(" START "))
        self.assertEqual(self.controller.calls, ["start"])

    def test_invalid_command_type(self):
        with self.assertRaises(TypeError):
            self.cli.handle_command(10)

    def test_invalid_controller_is_rejected(self):
        with self.assertRaises(TypeError):
            CLI(object())

    def test_controller_without_constraints_is_rejected(self):
        controller = FakeController(self.hospital)
        del controller.constraints

        with self.assertRaises(TypeError):
            CLI(controller)

    def test_command_error_is_reported_without_exiting(self):
        def fail():
            raise RuntimeError("test error")

        self.controller.start = fail
        output = io.StringIO()

        with redirect_stdout(output):
            result = self.cli.handle_command("1")

        self.assertTrue(result)
        self.assertIn("test error", output.getvalue())

    def test_run_returns_to_main_menu(self):
        output = io.StringIO()

        with patch.object(
            self.view,
            "read_command",
            side_effect=["start", "9"]
        ):
            with redirect_stdout(output):
                result = self.cli.run()

        self.assertEqual(result, "main_menu")
        self.assertEqual(self.controller.calls, ["start", "stop"])

    def test_run_reads_commands_until_exit(self):
        output = io.StringIO()

        with patch.object(
            self.view,
            "read_command",
            side_effect=["start", "exit"]
        ):
            with redirect_stdout(output):
                result = self.cli.run()

        self.assertEqual(result, "exit")
        self.assertEqual(self.controller.calls, ["start", "stop"])

    def test_run_exits_on_end_of_input(self):
        with patch.object(
            self.view,
            "read_command",
            side_effect=EOFError
        ):
            with redirect_stdout(io.StringIO()):
                self.cli.run()

        self.assertEqual(self.controller.calls, ["stop"])


class TestConsoleView(unittest.TestCase):
    def test_hospital_selection_repeats_after_invalid_input(self):
        view = ConsoleView()

        with patch(
            "builtins.input",
            side_effect=["wrong", "1"]
        ):
            with redirect_stdout(io.StringIO()) as output:
                selected = view.select_hospital()

        self.assertTrue(selected)
        self.assertIn("Neplatná volba", output.getvalue())

    def test_hospital_selection_can_return_to_main_menu(self):
        view = ConsoleView()

        with patch("builtins.input", return_value="0"):
            self.assertFalse(view.select_hospital())

    def test_main_menu_shows_hospital_and_scenario(self):
        output = io.StringIO()

        with redirect_stdout(output):
            ConsoleView().show_main_menu("Nemocnice", "V01")

        self.assertIn("Nemocnice: Nemocnice", output.getvalue())
        self.assertIn("Scénář: V01", output.getvalue())
        self.assertIn("Vybrat nemocnici", output.getvalue())

    def test_scenario_selection_uses_numeric_choice(self):
        view = ConsoleView()

        scenarios = {
            "V01": {"name": "Základní scénář"},
            "O4V": {"name": "Čtyřtýdenní scénář"}
        }

        with patch(
            "builtins.input",
            side_effect=["abc", "3", "1"]
        ):
            with redirect_stdout(io.StringIO()) as output:
                scenario_code = view.select_scenario(scenarios)

        self.assertEqual(scenario_code, "O4V")
        self.assertIn("O4V", output.getvalue())
        self.assertIn("Zadejte číslo scénáře", output.getvalue())
        self.assertIn("Zadané číslo není v nabídce", output.getvalue())

    def test_scenario_selection_can_return_to_main_menu(self):
        view = ConsoleView()

        with patch("builtins.input", return_value="0"):
            with redirect_stdout(io.StringIO()) as output:
                result = view.select_scenario({"V01": {}})

        self.assertIsNone(result)
        self.assertIn("0 – Zpět do hlavního menu", output.getvalue())

    def test_scenario_selection_accepts_scenario_code(self):
        view = ConsoleView()
        scenarios = {"V01": {}, "O4V": {}}

        with patch("builtins.input", return_value="o4v"):
            with redirect_stdout(io.StringIO()):
                result = view.select_scenario(scenarios)

        self.assertEqual(result, "O4V")

    def test_scenario_selection_rejects_empty_scenario_list(self):
        with self.assertRaises(ValueError):
            ConsoleView().select_scenario({})

    def test_scenario_selection_rejects_invalid_data_type(self):
        with self.assertRaises(TypeError):
            ConsoleView().select_scenario([])

    def test_show_message_writes_to_stdout(self):
        output = io.StringIO()

        with redirect_stdout(output):
            ConsoleView().show_message("Testovací zpráva")

        self.assertEqual(
            output.getvalue().strip(),
            "Testovací zpráva"
        )


if __name__ == "__main__":
    unittest.main()

