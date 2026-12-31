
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
        file_name – název souboru ve složce data

    Výstup:
        Vrátí absolutní cestu ke konfiguračnímu souboru.
    """
    if not isinstance(file_name, str) or not file_name.strip():
        raise ValueError("Název souboru musí být neprázdný text.")

    project_directory = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(project_directory, "data", file_name)


def _create_hospital_constraints():
    """
    Vstup:
        Bez vstupních parametrů.

    Výstup:
        Vrátí základní omezení pro vlastní směny nemocnice.
    """
    return [
        AvailabilityConstraint(),
        QualificationConstraint(),
        WorkloadConstraint(),
        RestConstraint(max_shifts_per_day=1),
    ]


def _create_controller(hospital, config, constraints):
    """
    Vstup:
        hospital – nemocnice s lékaři a směnami
        config – nastavení vyhledávání
        constraints – pravidla plánování

    Výstup:
        Vytvoří controller a připojí aplikační logger.
    """
    logger = AppLogger(_get_data_path("application.log"))
    return SchedulerController(hospital, config, constraints, logger)


def main(view=None):
    """
    Vstup:
        view – uživatelské rozhraní, výchozí je ConsoleView

    Výstup:
        Řídí hlavní menu, výběr nemocnice, scénářů a výpočet.
        Vrátí 0 při normálním ukončení, jinak 1.
    """
    if view is None:
        view = ConsoleView()

    try:
        config = load_settings(_get_data_path("settings.json"))
        scenarios_data = load_scenarios(_get_data_path("scenarios.json"))
        planning_start_date = load_planning_start_date(
            _get_data_path("settings.json")
        )
    except (OSError, TypeError, ValueError, RuntimeError) as error:
        view.show_message(f"Konfiguraci se nepodařilo načíst: {error}")
        return 1

    hospital = None
    active_hospital = None
    active_constraints = None
    selected_scenario = None

    while True:
        view.show_main_menu(
            hospital.name if hospital is not None else None,
            selected_scenario
        )

        try:
            choice = view.read_main_menu_command().strip()

            if choice == "1":
                if not view.select_hospital():
                    continue

                hospital = load_hospital(_get_data_path("hospital.json"))
                active_hospital = None
                active_constraints = None
                selected_scenario = None

                view.show_message(
                    f"Nemocnice '{hospital.name}' byla načtena."
                )

            elif choice == "2":
                if hospital is None:
                    view.show_message(
                        "Nejprve vyberte nemocnici v hlavním menu."
                    )
                    continue

                scenario_code = view.select_scenario(scenarios_data)

                if scenario_code is None:
                    continue

                active_hospital, active_constraints = create_scenario(
                    scenario_code,
                    scenarios_data,
                    planning_start_date,
                    hospital=hospital
                )

                if not validate_configuration(active_hospital, config):
                    raise ValueError(
                        "Vybraná kombinace nemocnice a scénáře není platná."
                    )

                selected_scenario = scenario_code

                view.show_message(
                    f"Scénář {scenario_code} byl nastaven."
                )

            elif choice == "3":
                if hospital is None:
                    view.show_message(
                        "Nejprve vyberte nemocnici v hlavním menu."
                    )
                    continue

                if not hospital.shifts:
                    view.show_message(
                        "Vybraná nemocnice nemá definované vlastní směny."
                    )
                    continue

                active_hospital = hospital
                active_constraints = _create_hospital_constraints()

                if not validate_configuration(active_hospital, config):
                    raise ValueError(
                        "Vlastní směny nemocnice nejsou platnou konfigurací."
                    )

                selected_scenario = "Vlastní směny"

                view.show_message(
                    "Budou použity vlastní směny nemocnice."
                )

            elif choice == "4":
                if active_hospital is None:
                    view.show_message(
                        "Nejprve vyberte nemocnici a scénář, "
                        "nebo vlastní směny."
                    )
                    continue

                controller = _create_controller(
                    active_hospital,
                    config,
                    active_constraints
                )

                result = CLI(controller, view).run()

                if result == "exit":
                    return 0

            elif choice == "0":
                view.show_message("Aplikace se ukončuje.")
                return 0

            else:
                view.show_message("Neplatná volba hlavního menu.")

        except (OSError, TypeError, ValueError, RuntimeError) as error:
            view.show_message(
                f"Operaci se nepodařilo provést: {error}"
            )

        except (EOFError, KeyboardInterrupt):
            view.show_message("Aplikace se ukončuje.")
            return 0


if __name__ == "__main__":
    raise SystemExit(main())

