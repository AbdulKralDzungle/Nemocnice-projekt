from exporter import export_schedules


class Command:
    """Základní rozhraní příkazu."""

    def execute(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Provede příkaz a vrátí informaci o pokračování CLI.
        """
        raise NotImplementedError


class ControllerCommand(Command):
    """Společný základ příkazů ovládajících controller."""

    action_name = None
    success_message = None

    def __init__(self, controller, view):
        """
        Vstup:
            controller – řadič plánování
            view – uživatelské rozhraní

        Výstup:
            Vytvoří příkaz navázaný na controller a view.
        """
        self.controller = controller
        self.view = view

    def execute(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Provede akci controlleru a zobrazí potvrzení.
        """
        getattr(self.controller, self.action_name)()
        self.view.show_message(self.success_message)
        return True


class StartCommand(ControllerCommand):
    """Spustí hledání rozvrhů."""

    action_name = "start"
    success_message = "Výpočet byl spuštěn."


class PauseCommand(ControllerCommand):
    """Pozastaví hledání rozvrhů."""

    action_name = "pause"
    success_message = "Výpočet byl pozastaven."


class ResumeCommand(ControllerCommand):
    """Obnoví pozastavené hledání."""

    action_name = "resume"
    success_message = "Výpočet byl obnoven."


class RestartCommand(ControllerCommand):
    """Restartuje hledání rozvrhů."""

    action_name = "restart"
    success_message = "Výpočet byl restartován."


class StopCommand(ControllerCommand):
    """Ukončí hledání rozvrhů."""

    action_name = "stop"
    success_message = "Výpočet byl ukončen."


class BackToMainMenuCommand(Command):
    """Bezpečně ukončí výpočetní režim a vrátí se do hlavního menu."""

    def __init__(self, controller, view):
        """
        Vstup:
            controller – řadič aktuálního výpočtu
            view – uživatelské rozhraní

        Výstup:
            Vytvoří příkaz pro návrat do hlavního menu.
        """
        self.controller = controller
        self.view = view

    def execute(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Zastaví výpočet a požádá CLI o návrat do hlavního menu.
        """
        self.controller.stop()
        self.view.show_message("Návrat do hlavního menu.")
        return False


class ShowProgressCommand(Command):
    """Zobrazí stav a průběh hledání."""

    def __init__(self, controller, view):
        """
        Vstup:
            controller – řadič plánování
            view – uživatelské rozhraní

        Výstup:
            Vytvoří příkaz pro zobrazení průběhu hledání.
        """
        self.controller = controller
        self.view = view

    def execute(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Předá aktuální stav výpočtu uživatelskému rozhraní.
        """
        status = self.controller.get_status()

        if not isinstance(status, dict):
            raise TypeError(
                "Controller vrátil neplatné informace o stavu."
            )

        self.view.show_progress(
            status,
            self.controller.get_solution_count()
        )
        return True


class ShowResultsCommand(Command):
    """Zobrazí nalezené rozvrhy."""

    def __init__(self, controller, view):
        """
        Vstup:
            controller – řadič plánování
            view – uživatelské rozhraní

        Výstup:
            Vytvoří příkaz pro zobrazení výsledků.
        """
        self.controller = controller
        self.view = view

    def execute(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Ověří úplnost a platnost rozvrhů a předá je k zobrazení.
        """
        results = self.controller.get_results()
        hospital = self.controller.hospital
        constraints = self.controller.constraints
        validation_results = []

        for schedule in results:
            is_complete = schedule.is_complete(hospital)
            is_valid = is_complete and all(
                constraint.is_complete(schedule, hospital)
                for constraint in constraints
            )
            validation_results.append((is_complete, is_valid))

        self.view.show_results(results, validation_results)
        return True


class ShowWorkersCommand(Command):
    """Zobrazí stav pracovních procesů."""

    def __init__(self, controller, view):
        """
        Vstup:
            controller – řadič plánování
            view – uživatelské rozhraní

        Výstup:
            Vytvoří příkaz pro zobrazení workerů.
        """
        self.controller = controller
        self.view = view

    def execute(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Zobrazí stavy výpočetních workerů.
        """
        status = self.controller.get_status()

        if not isinstance(status, dict):
            raise TypeError(
                "Controller vrátil neplatné informace o workerech."
            )

        self.view.show_workers(status.get("workers", {}))
        return True


class ShowMenuCommand(Command):
    """Znovu zobrazí nabídku řízení výpočtu."""

    def __init__(self, view, menu_items):
        """
        Vstup:
            view – uživatelské rozhraní
            menu_items – položky nabídky řízení výpočtu

        Výstup:
            Vytvoří příkaz pro zobrazení nabídky.
        """
        self.view = view
        self.menu_items = menu_items

    def execute(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Zobrazí nabídku řízení výpočtu.
        """
        self.view.show_menu(self.menu_items)
        return True


class ExitCommand(Command):
    """Ukončí aplikaci."""

    def __init__(self, controller, view):
        """
        Vstup:
            controller – řadič plánování
            view – uživatelské rozhraní

        Výstup:
            Vytvoří příkaz pro ukončení aplikace.
        """
        self.controller = controller
        self.view = view

    def execute(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Zastaví výpočet a ukončí CLI.
        """
        self.controller.stop()
        self.view.show_message("Aplikace se ukončuje.")
        return False


class ExportResultsCommand(Command):
    """Exportuje nalezené rozvrhy do JSON souboru."""

    def __init__(self, controller, view):
        """
        Vstup:
            controller – řadič plánování
            view – uživatelské rozhraní

        Výstup:
            Vytvoří příkaz pro export nalezených rozvrhů.
        """
        self.controller = controller
        self.view = view

    def execute(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Uloží nalezené rozvrhy do JSON souboru a zobrazí cestu.
        """
        output_path = export_schedules(
            self.controller.get_results(),
            self.controller.hospital
        )

        self.view.show_message(
            f"Rozvrhy byly exportovány do souboru: {output_path}"
        )
        return True
