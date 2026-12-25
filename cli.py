class CLI:

    def __init__(self, controller):
        """
        Vstup:
            controller – řadič plánování

        Výstup:
            Vytvoří příkazové rozhraní pro ovládání plánování.
        """

        self.controller = controller

    @property
    def controller(self):
        return self._controller

    @controller.setter
    def controller(self, value):
        required_methods = (
            "start",
            "pause",
            "resume",
            "restart",
            "stop",
            "get_status",
            "get_results",
            "get_solution_count"
        )

        for method_name in required_methods:
            if not callable(getattr(value, method_name, None)):
                raise TypeError(
                    "Controller neposkytuje všechny požadované metody."
                )

        if not hasattr(value, "hospital"):
            raise TypeError("Controller musí poskytovat nemocnici.")

        self._controller = value

    def run(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Spustí interaktivní nabídku a zpracovává příkazy uživatele.
        """

        self.show_menu()

        while True:
            try:
                command = input("Příkaz: ")
            except (EOFError, KeyboardInterrupt):
                print()
                self._exit_application()
                return

            if not self.handle_command(command):
                return

    def show_menu(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Vypíše dostupné příkazy aplikace.
        """

        print("\n=== Plánování lékařských služeb ===")
        print("1 – Spustit výpočet")
        print("2 – Pozastavit výpočet")
        print("3 – Obnovit výpočet")
        print("4 – Restartovat výpočet")
        print("5 – Ukončit výpočet")
        print("6 – Zobrazit stav a průběh")
        print("7 – Zobrazit výsledky")
        print("8 – Zobrazit pracovní procesy")
        print("9 – Zobrazit nabídku")
        print("0 – Ukončit aplikaci")

    def handle_command(self, command):
        """
        Vstup:
            command – příkaz zadaný uživatelem

        Výstup:
            Provede požadovanou operaci a vrací False při ukončení aplikace.
        """

        if not isinstance(command, str):
            raise TypeError("Příkaz musí být text.")

        command = command.strip().lower()

        try:
            if command in ("1", "start"):
                self.controller.start()
                print("Výpočet byl spuštěn.")

            elif command in ("2", "pause"):
                self.controller.pause()
                print("Výpočet byl pozastaven.")

            elif command in ("3", "resume"):
                self.controller.resume()
                print("Výpočet byl obnoven.")

            elif command in ("4", "restart"):
                self.controller.restart()
                print("Výpočet byl restartován.")

            elif command in ("5", "stop"):
                self.controller.stop()
                print("Výpočet byl ukončen.")

            elif command in ("6", "status", "progress"):
                self.show_progress()

            elif command in ("7", "results"):
                self.show_results()

            elif command in ("8", "workers"):
                self.show_workers()

            elif command in ("9", "menu", "help"):
                self.show_menu()

            elif command in ("0", "exit", "quit"):
                self._exit_application()
                return False

            elif command:
                print("Neznámý příkaz. Zobrazte nabídku příkazem 9.")

        except (RuntimeError, TypeError, ValueError) as error:
            print(f"Operaci se nepodařilo provést: {error}")

        return True

    def show_results(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Zobrazí nalezené rozvrhy včetně jejich obsazených směn.
        """

        results = self.controller.get_results()

        if not results:
            print("Zatím nebylo nalezeno žádné řešení.")
            return

        valid_count = 0
        incomplete_count = 0

        print("\n=== Nalezené rozvrhy ===")

        for index, schedule in enumerate(results, start=1):
            is_complete = schedule.is_complete(self.controller.hospital)

            if is_complete:
                valid_count += 1
                result_label = "PLATNÝ"
            else:
                incomplete_count += 1
                result_label = "NEÚPLNÝ"

            print(f"\nRozvrh {index}: {result_label}")

            for assignment in schedule.assignments:
                shift = assignment.shift

                doctors = ", ".join(
                    doctor.name for doctor in assignment.doctors
                )

                if not doctors:
                    doctors = "Neobsazeno"

                print(
                    f"{shift.date} | {shift.shift_type.name} | {doctors}"
                )

        print("\n=== Souhrn ===")
        print(f"Celkem rozvrhů: {len(results)}")
        print(f"Kompletní rozvrhy: {valid_count}")
        print(f"Neúplné rozvrhy: {incomplete_count}")

    def show_progress(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Zobrazí stav výpočtu, počet řešení a dobu jeho běhu.
        """

        status = self.controller.get_status()

        if not isinstance(status, dict):
            raise TypeError(
                "Controller vrátil neplatné informace o stavu."
            )

        state = status.get("status", "NEZNÁMÝ")

        solutions_found = status.get(
            "solutions_found",
            self.controller.get_solution_count()
        )

        elapsed_seconds = status.get("elapsed_seconds", 0)
        termination_reason = status.get("termination_reason")

        print("\n=== Stav výpočtu ===")
        print(f"Stav: {state}")
        print(f"Nalezená řešení: {solutions_found}")
        print(f"Doba běhu: {elapsed_seconds:.1f} s")

        if termination_reason:
            print(f"Důvod ukončení: {termination_reason}")

    def show_workers(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Zobrazí stav jednotlivých výpočetních pracovníků.
        """

        status = self.controller.get_status()

        if not isinstance(status, dict):
            raise TypeError(
                "Controller vrátil neplatné informace o stavu."
            )

        workers = status.get("workers", {})

        print("\n=== Výpočetní pracovníci ===")

        if not workers:
            print("Nejsou dostupné žádné informace o pracovnících.")
            return

        for worker_id, worker_status in sorted(workers.items()):
            print(f"Worker {worker_id}: {worker_status}")

    def _exit_application(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Bezpečně požádá controller o ukončení probíhajícího výpočtu.
        """

        try:
            self.controller.stop()
        except (RuntimeError, TypeError, ValueError) as error:
            print(f"Při ukončování došlo k chybě: {error}")

        print("Aplikace se ukončuje.")
