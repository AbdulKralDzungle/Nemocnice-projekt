import os

from cli import CLI
from config import (
    load_hospital,
    load_planning_start_date,
    load_scenarios,
    load_settings,
    validate_configuration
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

    return os.path.join(
        project_directory,
        "data",
        file_name
    )


def _select_configuration():
    """
    Vstup:
        Bez vstupních parametrů.

    Výstup:
        Vrátí nemocnici a její omezení načtené z JSON konfigurace.
    """

    while True:
        print("\n=== Výběr plánovací konfigurace ===")
        print("1 – Načíst vlastní nemocnici z hospital.json")
        print("2 – Vybrat modelový scénář")

        choice = input("Vyberte konfiguraci: ").strip()

        if choice == "1":
            hospital = load_hospital(
                _get_data_path("hospital.json")
            )

            return hospital, []

        if choice == "2":
            scenarios_data = load_scenarios(
                _get_data_path("scenarios.json")
            )

            print("\nDostupné scénáře:")

            for scenario_code in sorted(scenarios_data):
                print(scenario_code)

            scenario_code = input(
                "Zadejte označení scénáře: "
            ).strip()

            planning_start_date = load_planning_start_date(
                _get_data_path("settings.json")
            )

            return create_scenario(
                scenario_code,
                scenarios_data,
                planning_start_date
            )

        print("Neplatná volba. Zadejte 1 nebo 2.")


def main():
    """
    Vstup:
        Bez vstupních parametrů.

    Výstup:
        Načte konfiguraci, vytvoří aplikační objekty a spustí CLI.
        Samotné plánování zahajuje až uživatel prostřednictvím CLI.
    """

    try:
        config = load_settings(
            _get_data_path("settings.json")
        )

        hospital, constraints = _select_configuration()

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

        application = CLI(controller)
        application.run()

        return 0

    except (OSError, TypeError, ValueError, RuntimeError) as error:
        print(f"Aplikaci se nepodařilo spustit: {error}")
        return 1

    except (EOFError, KeyboardInterrupt):
        print("Spuštění aplikace bylo zrušeno.")
        return 0


if __name__ == "__main__":
    main()
