
import os
import unittest
from unittest.mock import patch

import main


class FakeHospital:
    name = "Testovací nemocnice"
    shifts = [object()]


class FakeView:
    def __init__(self, commands, scenario="V01"):
        self.commands = iter(commands)
        self.scenario = scenario
        self.messages = []
        self.main_menu_states = []
        self.hospital_selection_count = 0

    def show_main_menu(self, hospital_name=None, scenario_name=None):
        self.main_menu_states.append((hospital_name, scenario_name))

    def read_main_menu_command(self):
        return next(self.commands)

    def select_hospital(self):
        self.hospital_selection_count += 1
        return True

    def select_scenario(self, scenarios_data):
        return self.scenario

    def show_message(self, message):
        self.messages.append(message)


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

    def test_hospital_is_selected_before_scenario(self):
        view = FakeView(["1", "2", "4", "0"])
        hospital = FakeHospital()
        config = object()
        scenario_hospital = FakeHospital()
        constraints = [object()]

        with patch("main.load_settings", return_value=config), \
             patch("main.load_scenarios", return_value={"V01": {}}), \
             patch(
                 "main.load_planning_start_date",
                 return_value="2027-01-04"
             ), \
             patch(
                 "main.load_hospital",
                 return_value=hospital
             ) as load_hospital, \
             patch(
                 "main.create_scenario",
                 return_value=(scenario_hospital, constraints)
             ) as create_scenario, \
             patch("main.validate_configuration", return_value=True), \
             patch("main._create_controller") as create_controller, \
             patch("main.CLI") as cli_class:

            cli_class.return_value.run.return_value = "main_menu"
            result = main.main(view)

        self.assertEqual(result, 0)

        load_hospital.assert_called_once_with(
            main._get_data_path("hospital.json")
        )

        create_scenario.assert_called_once_with(
            "V01",
            {"V01": {}},
            "2027-01-04",
            hospital=hospital
        )

        create_controller.assert_called_once_with(
            scenario_hospital,
            config,
            constraints
        )

        self.assertEqual(view.hospital_selection_count, 1)
        self.assertIn(
            ("Testovací nemocnice", None),
            view.main_menu_states
        )
        self.assertIn(
            ("Testovací nemocnice", "V01"),
            view.main_menu_states
        )

    def test_main_menu_returns_after_calculation(self):
        view = FakeView(["1", "3", "4", "0"])
        hospital = FakeHospital()

        with patch("main.load_settings", return_value=object()), \
             patch("main.load_scenarios", return_value={"V01": {}}), \
             patch(
                 "main.load_planning_start_date",
                 return_value="2027-01-04"
             ), \
             patch("main.load_hospital", return_value=hospital), \
             patch("main.validate_configuration", return_value=True), \
             patch("main._create_controller") as create_controller, \
             patch("main.CLI") as cli_class:

            cli_class.return_value.run.return_value = "main_menu"
            result = main.main(view)

        self.assertEqual(result, 0)
        self.assertEqual(create_controller.call_count, 1)
        self.assertEqual(cli_class.return_value.run.call_count, 1)
        self.assertGreaterEqual(len(view.main_menu_states), 4)

    def test_scenario_selection_can_return_to_main_menu(self):
        view = FakeView(["1", "2", "0", "0"], scenario=None)
        hospital = FakeHospital()

        with patch("main.load_settings", return_value=object()), \
             patch("main.load_scenarios", return_value={"V01": {}}), \
             patch(
                 "main.load_planning_start_date",
                 return_value="2027-01-04"
             ), \
             patch("main.load_hospital", return_value=hospital), \
             patch("main.create_scenario") as create_scenario:

            result = main.main(view)

        self.assertEqual(result, 0)
        create_scenario.assert_not_called()
        self.assertEqual(
            view.main_menu_states,
            [
                (None, None),
                ("Testovací nemocnice", None),
                ("Testovací nemocnice", None),
            ]
        )

    def test_scenario_cannot_be_selected_before_hospital(self):
        view = FakeView(["2", "0"])

        with patch("main.load_settings", return_value=object()), \
             patch("main.load_scenarios", return_value={"V01": {}}), \
             patch(
                 "main.load_planning_start_date",
                 return_value="2027-01-04"
             ):

            result = main.main(view)

        self.assertEqual(result, 0)
        self.assertTrue(
            any(
                "Nejprve vyberte nemocnici" in item
                for item in view.messages
            )
        )

    def test_start_requires_selected_configuration(self):
        view = FakeView(["4", "0"])

        with patch("main.load_settings", return_value=object()), \
             patch("main.load_scenarios", return_value={"V01": {}}), \
             patch(
                 "main.load_planning_start_date",
                 return_value="2027-01-04"
             ):

            result = main.main(view)

        self.assertEqual(result, 0)
        self.assertTrue(
            any(
                "Nejprve vyberte nemocnici" in item
                for item in view.messages
            )
        )

    def test_configuration_loading_error_is_reported(self):
        view = FakeView(["0"])

        with patch(
            "main.load_settings",
            side_effect=OSError("soubor chybí")
        ):
            result = main.main(view)

        self.assertEqual(result, 1)
        self.assertIn("soubor chybí", view.messages[0])


if __name__ == "__main__":
    unittest.main()

