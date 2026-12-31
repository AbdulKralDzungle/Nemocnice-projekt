
from commands import (
    BackToMainMenuCommand,
    ExitCommand,
    ExportResultsCommand,
    PauseCommand,
    RestartCommand,
    ResumeCommand,
    ShowProgressCommand,
    ShowResultsCommand,
    ShowWorkersCommand,
    StartCommand,
    StopCommand,
)


class ConsoleView:
    """
    Zajišťuje komunikaci s uživatelem v terminálu.
    """

    MAIN_MENU_ITEMS = (
        ("1", "Vybrat nemocnici"),
        ("2", "Vybrat scénář"),
        ("3", "Použít vlastní směny nemocnice"),
        ("4", "Otevřít řízení výpočtu"),
        ("0", "Ukončit aplikaci"),
    )

    def show_main_menu(self, hospital_name=None, scenario_name=None):
        """
        Vstup:
            hospital_name – název vybrané nemocnice
            scenario_name – název vybraného scénáře

        Výstup:
            Zobrazí hlavní nabídku a aktuální výběr.
        """
        lines = [
            "",
            "=== Hlavní menu ===",
            f"Nemocnice: {hospital_name or 'Nevybrána'}",
            f"Scénář: {scenario_name or 'Nevybrán'}",
        ]

        lines.extend(
            f"{number} – {label}"
            for number, label in self.MAIN_MENU_ITEMS
        )

        self._display(lines)

    def read_main_menu_command(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Vrátí příkaz zadaný v hlavním menu.
        """
        return self._prompt("Hlavní menu – volba: ").strip()

    def select_hospital(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Potvrdí výběr nemocnice z hospital.json nebo vrátí False.
        """
        self._display([
            "",
            "Dostupná nemocnice:",
            "1 – Nemocnice z data/hospital.json",
            "0 – Zpět do hlavního menu",
        ])

        while True:
            choice = self._prompt("Vyberte nemocnici: ").strip()

            if choice == "1":
                return True

            if choice == "0":
                return False

            self.show_message("Neplatná volba. Zadejte 1 nebo 0.")

    def select_scenario(self, scenarios_data):
        """
        Vstup:
            scenarios_data – dostupné scénáře načtené z JSON

        Výstup:
            Vrátí kód scénáře vybraného číslem nebo kódem.
        """
        if not isinstance(scenarios_data, dict):
            raise TypeError("Data scénářů musí být slovník.")

        scenario_codes = sorted(scenarios_data)

        if not scenario_codes:
            raise ValueError("Není dostupný žádný scénář.")

        while True:
            lines = ["", "Dostupné scénáře:"]

            for index, code in enumerate(scenario_codes, start=1):
                scenario = scenarios_data[code]

                if isinstance(scenario, dict):
                    name = scenario.get("name", code)
                    description = scenario.get("description", "")
                else:
                    name = code
                    description = ""

                lines.append(f"{index} – {code}: {name}")

                if description:
                    lines.append(f"    {description}")

            lines.append("0 – Zpět do hlavního menu")
            self._display(lines)

            choice = self._prompt(
                "Vyberte číslo scénáře nebo jeho kód: "
            ).strip()

            if choice == "0":
                return None

            if choice.upper() in scenario_codes:
                return choice.upper()

            if not choice.isdecimal():
                self.show_message(
                    "Zadejte číslo scénáře nebo platný kód."
                )
                continue

            selected_index = int(choice)

            if 1 <= selected_index <= len(scenario_codes):
                return scenario_codes[selected_index - 1]

            self.show_message("Zadané číslo není v nabídce.")

    def read_command(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Vrátí příkaz zadaný uživatelem.
        """
        return self._prompt("Příkaz: ")

    def show_menu(self, menu_items):
        """
        Vstup:
            menu_items – čísla a popisy dostupných příkazů

        Výstup:
            Zobrazí nabídku řízení výpočtu.
        """
        lines = [
            "",
            "=== Řízení plánování lékařských služeb ===",
        ]

        lines.extend(
            f"{number} – {label}"
            for number, label in menu_items
        )

        self._display(lines)

    def show_message(self, message):
        """
        Vstup:
            message – text zprávy

        Výstup:
            Zobrazí zprávu uživateli.
        """
        self._display([message])

    def show_progress(self, status, fallback_solution_count):
        """
        Vstup:
            status – informace o aktuálním stavu výpočtu
            fallback_solution_count – počet nalezených řešení

        Výstup:
            Zobrazí stav, počet řešení a dobu běhu.
        """
        lines = [
            "",
            "=== Stav výpočtu ===",
            f"Stav: {status.get('status', 'NEZNÁMÝ')}",
            (
                "Nalezená řešení: "
                f"{status.get('solutions_found', fallback_solution_count)}"
            ),
            f"Doba běhu: {status.get('elapsed_seconds', 0):.1f} s",
        ]

        termination_reason = status.get("termination_reason")

        if termination_reason:
            lines.append(f"Důvod ukončení: {termination_reason}")

        self._display(lines)

    def show_results(self, results, validation_results):
        """
        Vstup:
            results – nalezené rozvrhy
            validation_results – dvojice úplnosti a platnosti rozvrhů

        Výstup:
            Zobrazí rozvrhy a souhrn jejich platnosti.
        """
        if not results:
            self.show_message("Zatím nebylo nalezeno žádné řešení.")
            return

        valid_count = 0
        incomplete_count = 0
        invalid_count = 0

        lines = ["", "=== Nalezené rozvrhy ==="]

        for index, schedule in enumerate(results, start=1):
            is_complete, is_valid = validation_results[index - 1]

            if is_valid:
                label = "PLATNÝ"
                valid_count += 1
            elif not is_complete:
                label = "NEÚPLNÝ"
                incomplete_count += 1
            else:
                label = "NEPLATNÝ – PORUŠUJE OMEZENÍ"
                invalid_count += 1

            lines.extend(["", f"Rozvrh {index}: {label}"])

            for assignment in schedule.assignments:
                shift = assignment.shift
                doctors = ", ".join(
                    doctor.name
                    for doctor in assignment.doctors
                )

                lines.append(
                    f"{shift.date} | {shift.shift_type.name} | "
                    f"{doctors or 'Neobsazeno'}"
                )

        lines.extend([
            "",
            "=== Souhrn ===",
            f"Celkem rozvrhů: {len(results)}",
            f"Platné rozvrhy: {valid_count}",
            f"Neúplné rozvrhy: {incomplete_count}",
            f"Rozvrhy porušující omezení: {invalid_count}",
        ])

        self._display(lines)

    def show_workers(self, workers):
        """
        Vstup:
            workers – slovník stavů výpočetních procesů

        Výstup:
            Zobrazí stav jednotlivých workerů.
        """
        lines = ["", "=== Výpočetní pracovníci ==="]

        lines.extend(
            f"Worker {worker_id}: {worker_status}"
            for worker_id, worker_status in sorted(workers.items())
        )

        if not workers:
            lines.append(
                "Nejsou dostupné žádné informace o pracovnících."
            )

        self._display(lines)

    @staticmethod
    def _display(lines):
        """
        Vstup:
            lines – řádky určené k zobrazení

        Výstup:
            Vypíše připravené řádky.
        """
        print("\n".join(str(line) for line in lines))

    @staticmethod
    def _prompt(message):
        """
        Vstup:
            message – text zobrazený před načtením vstupu

        Výstup:
            Vrátí text zadaný uživatelem.
        """
        return input(message)


class CLI:
    """
    Přijímá příkazy pro řízení jednoho výpočtu.
    """

    MENU_ITEMS = (
        ("1", "Spustit výpočet"),
        ("2", "Pozastavit výpočet"),
        ("3", "Obnovit výpočet"),
        ("4", "Restartovat výpočet"),
        ("5", "Ukončit výpočet"),
        ("6", "Zobrazit stav a průběh"),
        ("7", "Zobrazit výsledky"),
        ("8", "Zobrazit pracovní procesy"),
        ("9", "Zpět do hlavního menu"),
        ("10", "Exportovat rozvrhy do JSON"),
        ("0", "Ukončit aplikaci"),
    )

    def __init__(self, controller, view=None):
        """
        Vstup:
            controller – řadič plánování
            view – uživatelské rozhraní nebo None

        Výstup:
            Vytvoří CLI a připraví dostupné příkazy.
        """
        self.controller = controller
        self.view = view if view is not None else ConsoleView()
        self.commands = self._create_commands()

    @property
    def controller(self):
        return self._controller

    @controller.setter
    def controller(self, value):
        """
        Vstup:
            value – objekt poskytující rozhraní SchedulerController

        Výstup:
            Uloží ověřený controller.
        """
        required_methods = (
            "start",
            "pause",
            "resume",
            "restart",
            "stop",
            "get_status",
            "get_results",
            "get_solution_count",
        )

        if not all(
            callable(getattr(value, name, None))
            for name in required_methods
        ):
            raise TypeError(
                "Controller neposkytuje všechny požadované metody."
            )

        if not hasattr(value, "hospital"):
            raise TypeError("Controller musí poskytovat nemocnici.")

        if not hasattr(value, "constraints"):
            raise TypeError("Controller musí poskytovat omezení.")

        self._controller = value

    def _create_commands(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Vytvoří příkazy a jejich textové alternativy.
        """
        commands = {
            "1": StartCommand(self.controller, self.view),
            "2": PauseCommand(self.controller, self.view),
            "3": ResumeCommand(self.controller, self.view),
            "4": RestartCommand(self.controller, self.view),
            "5": StopCommand(self.controller, self.view),
            "6": ShowProgressCommand(self.controller, self.view),
            "7": ShowResultsCommand(self.controller, self.view),
            "8": ShowWorkersCommand(self.controller, self.view),
            "9": BackToMainMenuCommand(self.controller, self.view),
            "10": ExportResultsCommand(self.controller, self.view),
            "0": ExitCommand(self.controller, self.view),
        }

        aliases = {
            "start": "1",
            "pause": "2",
            "resume": "3",
            "restart": "4",
            "stop": "5",
            "status": "6",
            "progress": "6",
            "results": "7",
            "workers": "8",
            "export": "10",
            "menu": "9",
            "mainmenu": "9",
            "exit": "0",
            "quit": "0",
        }

        commands.update({
            alias: commands[number]
            for alias, number in aliases.items()
        })

        return commands

    def run(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Vrátí main_menu při návratu do hlavního menu, jinak exit.
        """
        self.view.show_menu(self.MENU_ITEMS)

        while True:
            try:
                command = self.view.read_command()
            except (EOFError, KeyboardInterrupt):
                self.handle_command("0")
                return "exit"

            normalized = command.strip().lower()

            if normalized in ("9", "menu", "mainmenu"):
                if not self.handle_command(command):
                    return "main_menu"
                continue

            if normalized in ("0", "exit", "quit"):
                self.handle_command(command)
                return "exit"

            self.handle_command(command)

    def handle_command(self, command):
        """
        Vstup:
            command – příkaz zadaný uživatelem

        Výstup:
            Provede příkaz a vrátí informaci o pokračování CLI.
        """
        if not isinstance(command, str):
            raise TypeError("Příkaz musí být text.")

        selected_command = self.commands.get(
            command.strip().lower()
        )

        if selected_command is None:
            if command.strip():
                self.view.show_message(
                    "Neznámý příkaz. Pro návrat použijte 9."
                )
            return True

        try:
            return selected_command.execute()
        except (OSError, RuntimeError, TypeError, ValueError) as error:
            self.view.show_message(
                f"Operaci se nepodařilo provést: {error}"
            )
            return True

