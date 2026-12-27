import os
import unittest
from unittest.mock import patch

import main


class FakeHospital:
    pass


class FakeConfig:
    pass


class FakeLogger:

    def __init__(self, path):
        self.path = path


class TestMain(unittest.TestCase):

    def test_get_data_path(self):
        path = main._get_data_path("settings.json")

        self.assertTrue(
            path.endswith(os.path.join("data", "settings.json"))
        )

        self.assertTrue(os.path.isabs(path))

    def test_get_data_path_rejects_empty_name(self):
        with self.assertRaises(ValueError):
            main._get_data_path(" ")

    @patch("builtins.input", return_value="1")
    @patch("main.load_hospital")
    def test_select_hospital_configuration(
        self,
        load_hospital,
        user_input
    ):
        hospital = FakeHospital()
        load_hospital.return_value = hospital

        selected_hospital, constraints = main._select_configuration()

        load_hospital.assert_called_once_with(
            main._get_data_path("hospital.json")
        )

        self.assertIs(selected_hospital, hospital)
        self.assertEqual(constraints, [])

    @patch("builtins.input", side_effect=["2", "VU3"])
    @patch("main.create_scenario")
    @patch("main.load_planning_start_date", return_value="2027-01-04")
    @patch("main.load_scenarios", return_value={"V01": {}, "VU3": {}})
    def test_select_scenario_configuration(
        self,
        load_scenarios,
        load_start_date,
        create_scenario,
        user_input
    ):
        expected = (FakeHospital(), [object()])
        create_scenario.return_value = expected

        result = main._select_configuration()

        self.assertEqual(result, expected)

        create_scenario.assert_called_once_with(
            "VU3",
            {"V01": {}, "VU3": {}},
            "2027-01-04"
        )

        load_scenarios.assert_called_once_with(
            main._get_data_path("scenarios.json")
        )

        load_start_date.assert_called_once_with(
            main._get_data_path("settings.json")
        )

    @patch("main.CLI")
    @patch("main.SchedulerController")
    @patch("main.AppLogger", FakeLogger)
    @patch("main._select_configuration")
    @patch("main.load_settings", return_value=FakeConfig())
    @patch("main.validate_configuration", return_value=True)
    def test_main_builds_application_and_runs_cli(
        self,
        validate_configuration,
        load_settings,
        select_configuration,
        scheduler_controller,
        cli_class
    ):
        hospital = FakeHospital()
        config = load_settings.return_value
        constraints = [object()]

        select_configuration.return_value = (
            hospital,
            constraints
        )

        result = main.main()

        self.assertEqual(result, 0)

        controller_args = scheduler_controller.call_args.args

        self.assertIs(controller_args[0], hospital)
        self.assertIs(controller_args[1], config)
        self.assertIs(controller_args[2], constraints)
        self.assertIsInstance(controller_args[3], FakeLogger)

        cli_class.assert_called_once_with(
            scheduler_controller.return_value
        )

        cli_class.return_value.run.assert_called_once_with()

    @patch("main.CLI")
    @patch("main._select_configuration")
    @patch("main.load_settings", return_value=FakeConfig())
    @patch("main.validate_configuration", return_value=False)
    def test_main_rejects_invalid_configuration(
        self,
        validate_configuration,
        load_settings,
        select_configuration,
        cli_class
    ):
        select_configuration.return_value = (
            FakeHospital(),
            []
        )

        result = main.main()

        self.assertEqual(result, 1)
        cli_class.assert_not_called()

    @patch("builtins.input", side_effect=["wrong", "1"])
    @patch("main.load_hospital", return_value=FakeHospital())
    def test_select_configuration_repeats_after_invalid_choice(
        self,
        load_hospital,
        user_input
    ):
        hospital, constraints = main._select_configuration()

        self.assertIsInstance(hospital, FakeHospital)
        self.assertEqual(constraints, [])
        self.assertEqual(user_input.call_count, 2)


if __name__ == "__main__":
    unittest.main()
