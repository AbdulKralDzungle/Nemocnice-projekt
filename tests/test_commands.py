import unittest
from unittest.mock import Mock, patch

from commands import (
    Command,
    ExitCommand,
    ExportResultsCommand,
    PauseCommand,
    RestartCommand,
    ResumeCommand,
    ShowMenuCommand,
    ShowProgressCommand,
    ShowResultsCommand,
    ShowWorkersCommand,
    StartCommand,
    StopCommand,
)

from models import (
    Assignment,
    Doctor,
    Hospital,
    Schedule,
    Shift,
    ShiftType
)


class TestCommandInterface(unittest.TestCase):
    def test_base_command_requires_execute_implementation(self):
        with self.assertRaises(NotImplementedError):
            Command().execute()


class TestControllerCommands(unittest.TestCase):
    def setUp(self):
        self.controller = Mock()
        self.view = Mock()

    def test_start_command(self):
        result = StartCommand(self.controller, self.view).execute()

        self.controller.start.assert_called_once_with()
        self.view.show_message.assert_called_once_with(
            "Výpočet byl spuštěn."
        )
        self.assertTrue(result)

    def test_pause_command(self):
        result = PauseCommand(self.controller, self.view).execute()

        self.controller.pause.assert_called_once_with()
        self.view.show_message.assert_called_once_with(
            "Výpočet byl pozastaven."
        )
        self.assertTrue(result)

    def test_resume_command(self):
        result = ResumeCommand(self.controller, self.view).execute()

        self.controller.resume.assert_called_once_with()
        self.view.show_message.assert_called_once_with(
            "Výpočet byl obnoven."
        )
        self.assertTrue(result)

    def test_restart_command(self):
        result = RestartCommand(self.controller, self.view).execute()

        self.controller.restart.assert_called_once_with()
        self.view.show_message.assert_called_once_with(
            "Výpočet byl restartován."
        )
        self.assertTrue(result)

    def test_stop_command(self):
        result = StopCommand(self.controller, self.view).execute()

        self.controller.stop.assert_called_once_with()
        self.view.show_message.assert_called_once_with(
            "Výpočet byl ukončen."
        )
        self.assertTrue(result)


class TestDisplayCommands(unittest.TestCase):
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

        self.controller = Mock()
        self.controller.get_status.return_value = {
            "status": "RUNNING",
            "workers": {1: "RUNNING"}
        }

        self.controller.get_solution_count.return_value = 3
        self.controller.get_results.return_value = [self.schedule]
        self.controller.hospital = self.hospital
        self.controller.constraints = []

        self.view = Mock()

    def test_show_progress_command(self):
        result = ShowProgressCommand(
            self.controller,
            self.view
        ).execute()

        self.view.show_progress.assert_called_once_with(
            self.controller.get_status.return_value,
            3
        )

        self.assertTrue(result)

    def test_show_progress_rejects_invalid_status(self):
        self.controller.get_status.return_value = None

        with self.assertRaises(TypeError):
            ShowProgressCommand(
                self.controller,
                self.view
            ).execute()

    def test_show_results_command_checks_completeness_and_constraints(self):
        result = ShowResultsCommand(
            self.controller,
            self.view
        ).execute()

        self.view.show_results.assert_called_once_with(
            [self.schedule],
            [(True, True)]
        )

        self.assertTrue(result)

    def test_show_results_marks_schedule_invalid_when_constraint_fails(self):
        constraint = Mock()
        constraint.is_complete.return_value = False

        self.controller.constraints = [constraint]

        result = ShowResultsCommand(
            self.controller,
            self.view
        ).execute()

        self.view.show_results.assert_called_once_with(
            [self.schedule],
            [(True, False)]
        )

        constraint.is_complete.assert_called_once_with(
            self.schedule,
            self.hospital
        )

        self.assertTrue(result)

    def test_show_results_handles_incomplete_schedule(self):
        incomplete_schedule = Schedule()
        self.controller.get_results.return_value = [incomplete_schedule]

        result = ShowResultsCommand(
            self.controller,
            self.view
        ).execute()

        self.view.show_results.assert_called_once_with(
            [incomplete_schedule],
            [(False, False)]
        )

        self.assertTrue(result)

    def test_show_workers_command(self):
        result = ShowWorkersCommand(
            self.controller,
            self.view
        ).execute()

        self.view.show_workers.assert_called_once_with(
            {1: "RUNNING"}
        )

        self.assertTrue(result)

    def test_show_workers_rejects_invalid_status(self):
        self.controller.get_status.return_value = []

        with self.assertRaises(TypeError):
            ShowWorkersCommand(
                self.controller,
                self.view
            ).execute()

    def test_show_menu_command(self):
        menu_items = (("1", "Start"),)

        result = ShowMenuCommand(
            self.view,
            menu_items
        ).execute()

        self.view.show_menu.assert_called_once_with(menu_items)

        self.assertTrue(result)

    def test_exit_command(self):
        result = ExitCommand(
            self.controller,
            self.view
        ).execute()

        self.controller.stop.assert_called_once_with()
        self.view.show_message.assert_called_once_with(
            "Aplikace se ukončuje."
        )

        self.assertFalse(result)


class TestExportResultsCommand(unittest.TestCase):
    def test_export_results_command(self):
        controller = Mock()
        controller.get_results.return_value = ["schedule"]
        controller.hospital = "hospital"
        view = Mock()

        with patch(
            "commands.export_schedules",
            return_value="/tmp/results.json"
        ) as export_schedules:
            result = ExportResultsCommand(controller, view).execute()

        export_schedules.assert_called_once_with(
            ["schedule"],
            "hospital"
        )
        view.show_message.assert_called_once_with(
            "Rozvrhy byly exportovány do souboru: /tmp/results.json"
        )
        self.assertTrue(result)

    def test_export_results_command_propagates_export_error(self):
        controller = Mock()
        controller.get_results.return_value = []
        controller.hospital = "hospital"
        view = Mock()

        with patch(
            "commands.export_schedules",
            side_effect=OSError("Nelze vytvořit soubor")
        ):
            with self.assertRaises(OSError):
                ExportResultsCommand(controller, view).execute()

        view.show_message.assert_not_called()


if __name__ == "__main__":
    unittest.main()
