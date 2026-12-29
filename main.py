import os

from cli import CLI, ConsoleView
from constraints import (
    AvailabilityConstraint,
    QualificationConstraint,
    RestConstraint,
    WorkloadConstraint,
)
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
        view – rozhraní pro komunikaci s uživatelem

    Výstup:
        Vrátí nemocnici a její omezení podle zvolené konfigurace.
    """

    if view is None:
        view = ConsoleView()

    choice = view.select_configuration()

    if choice == "1":
        hospital = load_hospital(_get_data_path("hospital.json"))

        constraints = [
            AvailabilityConstraint(),
            QualificationConstraint(),
            WorkloadConstraint(),
            RestConstraint(max_shifts_per_day=1),
        ]

        return hospital, constraints

    if choice == "2":
        scenarios_data = load_scenarios(
            _get_data_path("scenarios.json")
        )

        scenario_code = view.select_scenario(scenarios_data)

        planning_start_date = load_planning_start_date(
            _get_data_path("settings.json")
        )

        return create_scenario(
            scenario_code,
            scenarios_data,
            planning_start_date
        )

    raise ValueError("Neplatný zdroj plánovací konfigurace.")


def main(view=None):
    """
    Vstup:
        view – volitelné uživatelské rozhraní, výchozí je ConsoleView

    Výstup:
        Načte konfiguraci, vytvoří aplikační objekty a spustí CLI.
        Vrátí 0 při normálním ukončení, jinak 1.
    """

    if view is None:
        view = ConsoleView()

    try:
        config = load_settings(
            _get_data_path("settings.json")
        )

        hospital, constraints = _select_configuration(view)

        if not validate_configuration(hospital, config):
            raise ValueError(
                "Vybraná konfigurace nemocnice není platná pro plánování."
            )

        logger = AppLogger(
            _get_data_path("application.log")
        )

        controller = SchedulerController(
            hospital,
            config,
            constraints,
            logger
        )

        CLI(controller, view).run()

        return 0

    except (OSError, TypeError, ValueError, RuntimeError) as error:
        view.show_message(
            f"Aplikaci se nepodařilo spustit: {error}"
        )
        return 1

    except (EOFError, KeyboardInterrupt):
        view.show_message(
            "Spuštění aplikace bylo zrušeno."
        )
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
