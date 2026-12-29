import os
import unittest
from unittest.mock import patch

import main

from constraints import (
    AvailabilityConstraint,
    QualificationConstraint,
    RestConstraint,
    WorkloadConstraint,
)


class FakeHospital:
    pass


class FakeConfig:
    pass


class FakeView:
    def __init__(self, configuration="1", scenario="V01"):
        self.configuration = configuration
        self.scenario = scenario
        self.messages = []
        self.configuration_calls = 0
        self.scenario_calls = []

    def select_configuration(self):
        self.configuration_calls += 1
        return self.configuration

    def select_scenario(self, scenarios_data):
        self.scenario_calls.append(scenarios_data)
        return self.scenario

    def show_message(self, message):
        self.messages.append(message)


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

    @patch("main.load_hospital")
    def test_select_hospital_configuration(self, load_hospital):
        hospital = FakeHospital()
        load_hospital.return_value = hospital

        view = FakeView(configuration="1")

        selected_hospital, constraints = main._select_configuration(view)

        load_hospital.assert_called_once_with(
            main._get_data_path("hospital.json")
        )

        self.assertIs(selected_hospital, hospital)
        self.assertEqual(len(constraints), 4)

        self.assertIsInstance(
            constraints[0],
            AvailabilityConstraint
        )

        self.assertIsInstance(
            constraints[1],
            QualificationConstraint
        )

        self.assertIsInstance(
            constraints[2],
            WorkloadConstraint
        )

        self.assertIsInstance(
            constraints[3],
            RestConstraint
        )

        self.assertEqual(
            constraints[3].max_shifts_per_day,
            1
        )

        self.assertEqual(view.configuration_calls, 1)

    @patch("main.create_scenario")
    @patch("main.load_planning_start_date", return_value="2027-01-04")
    @patch("main.load_scenarios", return_value={"V01": {}, "VU3": {}})
    def test_select_scenario_configuration(
        self,
        load_scenarios,
        load_start_date,
        create_scenario
    ):
        expected = (FakeHospital(), [object()])
        create_scenario.return_value = expected

        view = FakeView(
            configuration="2",
            scenario="VU3"
        )

        result = main._select_configuration(view)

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

        self.assertEqual(len(view.scenario_calls), 1)

    def test_select_configuration_rejects_unknown_choice(self):
        with self.assertRaises(ValueError):
            main._select_configuration(
                FakeView(configuration="3")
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

        view = FakeView()

        result = main.main(view)

        self.assertEqual(result, 0)

        controller_args = scheduler_controller.call_args.args

        self.assertIs(controller_args[0], hospital)
        self.assertIs(controller_args[1], config)
        self.assertIs(controller_args[2], constraints)
        self.assertIsInstance(controller_args[3], FakeLogger)

        cli_class.assert_called_once_with(
            scheduler_controller.return_value,
            view
        )

        cli_class.return_value.run.assert_called_once_with()

        validate_configuration.assert_called_once_with(
            hospital,
            config
        )

    @patch("main._select_configuration")
    @patch("main.load_settings", return_value=FakeConfig())
    @patch("main.validate_configuration", return_value=False)
    def test_main_rejects_invalid_configuration(
        self,
        validate_configuration,
        load_settings,
        select_configuration
    ):
        select_configuration.return_value = (
            FakeHospital(),
            []
        )

        view = FakeView()

        result = main.main(view)

        self.assertEqual(result, 1)

        self.assertTrue(
            any(
                "není platná" in message
                for message in view.messages
            )
        )

    @patch(
        "main._select_configuration",
        side_effect=OSError("file missing")
    )
    @patch("main.load_settings", return_value=FakeConfig())
    def test_main_reports_startup_error(
        self,
        load_settings,
        select_configuration
    ):
        view = FakeView()

        result = main.main(view)

        self.assertEqual(result, 1)
        self.assertIn("file missing", view.messages[0])


if __name__ == "__main__":
    unittest.main()
