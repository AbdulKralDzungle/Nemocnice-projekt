import os

from cli import CLI, ConsoleView
from config import (
    load_hospital,
    load_planning_start_date,
    load_scenarios,
    load_settings,
    validate_configuration,
)
from controller import SchedulerController
from logger import AppLogger
from scenarios import create_scenario


def _get_data_path(file_name):
    """
    Vstup:
        file_name – název souboru uloženého ve složce data

    Výstup:
        Vrátí absolutní cestu k souboru.
    """
    if not isinstance(file_name, str) or not file_name.strip():
        raise ValueError("Název souboru musí být neprázdný text.")

    project_directory = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(project_directory, "data", file_name)


def _select_configuration(view=None):
    """
    Vstup:
        view – rozhraní pro výběr scénáře a zobrazení zpráv

    Výstup:
        Vrátí nemocnici a omezení sestavené z nemocnice a scénáře.
    """
    if view is None:
        view = ConsoleView()

    hospital = load_hospital(_get_data_path("hospital.json"))
    view.show_message(f"Načtena nemocnice: {hospital.name}")

    scenarios_data = load_scenarios(_get_data_path("scenarios.json"))
    scenario_code = view.select_scenario(scenarios_data)

    planning_start_date = load_planning_start_date(
        _get_data_path("settings.json")
    )

    return create_scenario(
        hospital,
        scenario_code,
        scenarios_data,
        planning_start_date
    )


def main(view=None):
    """
    Vstup:
        view – uživatelské rozhraní nebo None pro výchozí terminál

    Výstup:
        Spouští opakované plánování do ukončení aplikace.
        Vrátí 0 při normálním ukončení, jinak 1.
    """
    if view is None:
        view = ConsoleView()

    try:
        config = load_settings(_get_data_path("settings.json"))
        logger = AppLogger(_get_data_path("application.log"))

        while True:
            hospital, constraints = _select_configuration(view)

            if not validate_configuration(hospital, config):
                raise ValueError(
                    "Vybraná konfigurace nemocnice není platná pro plánování."
                )

            controller = SchedulerController(
                hospital,
                config,
                constraints,
                logger
            )

            next_action = CLI(controller, view).run()

            if next_action != "configuration":
                return 0

    except (OSError, TypeError, ValueError, RuntimeError) as error:
        view.show_message(
            f"Aplikaci se nepodařilo spustit: {error}"
        )
        return 1

    except (EOFError, KeyboardInterrupt):
        view.show_message("Aplikace byla ukončena uživatelem.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
