import unittest
from unittest.mock import Mock

from commands import (
    Command,
    ExitCommand,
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
        self.controller = Mock()
        self.controller.get_status.return_value = {
            "status": "RUNNING",
            "workers": {1: "RUNNING"}
        }
        self.controller.get_solution_count.return_value = 3
        self.controller.get_results.return_value = ["schedule"]
        self.controller.hospital = "hospital"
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

    def test_show_results_command(self):
        result = ShowResultsCommand(
            self.controller,
            self.view
        ).execute()

        self.view.show_results.assert_called_once_with(
            ["schedule"],
            "hospital"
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


if __name__ == "__main__":
    unittest.main()
