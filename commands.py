class Command:
    """
    Základní rozhraní příkazu.

    Každý konkrétní příkaz implementuje metodu execute().
    """

    next_action = "continue"

    def execute(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Provede příkaz a vrátí informaci, zda má CLI pokračovat.
        """
        raise NotImplementedError


class ControllerCommand(Command):
    """
    Společný základ příkazů, které volají metodu controlleru.
    """

    action_name = None
    success_message = None

    def __init__(self, controller, view):
        """
        Vstup:
            controller – řadič plánování
            view – uživatelské rozhraní

        Výstup:
            Vytvoří příkaz pracující s controllerem.
        """
        self.controller = controller
        self.view = view

    def execute(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Zavolá odpovídající metodu controlleru a zobrazí zprávu.
        """
        getattr(self.controller, self.action_name)()
        self.view.show_message(self.success_message)
        return True


class StartCommand(ControllerCommand):
    """
    Spustí hledání rozvrhů.
    """

    action_name = "start"
    success_message = "Výpočet byl spuštěn."


class PauseCommand(ControllerCommand):
    """
    Pozastaví hledání rozvrhů.
    """

    action_name = "pause"
    success_message = "Výpočet byl pozastaven."


class ResumeCommand(ControllerCommand):
    """
    Obnoví pozastavené hledání.
    """

    action_name = "resume"
    success_message = "Výpočet byl obnoven."


class RestartCommand(ControllerCommand):
    """
    Restartuje hledání rozvrhů.
    """

    action_name = "restart"
    success_message = "Výpočet byl restartován."


class StopCommand(ControllerCommand):
    """
    Ukončí hledání rozvrhů.
    """

    action_name = "stop"
    success_message = "Výpočet byl ukončen."


class ShowProgressCommand(Command):
    """
    Zobrazí stav a průběh hledání.
    """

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
    """
    Zobrazí nalezené rozvrhy.
    """

    def __init__(self, controller, view):
        """
        Vstup:
            controller – řadič plánování
            view – uživatelské rozhraní

        Výstup:
            Vytvoří příkaz pro zobrazení a kontrolu výsledků.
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
            is_valid = is_complete

            if is_valid:
                for constraint in constraints:
                    if not constraint.is_complete(schedule, hospital):
                        is_valid = False
                        break

            validation_results.append((is_complete, is_valid))

        self.view.show_results(results, validation_results)
        return True


class ShowWorkersCommand(Command):
    """
    Zobrazí stav výpočetních procesů.
    """

    def __init__(self, controller, view):
        """
        Vstup:
            controller – řadič plánování
            view – uživatelské rozhraní

        Výstup:
            Vytvoří příkaz pro zobrazení výpočetních procesů.
        """
        self.controller = controller
        self.view = view

    def execute(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Předá stavy výpočetních procesů uživatelskému rozhraní.
        """
        status = self.controller.get_status()

        if not isinstance(status, dict):
            raise TypeError(
                "Controller vrátil neplatné informace o workerech."
            )

        self.view.show_workers(status.get("workers", {}))
        return True


class ShowMenuCommand(Command):
    """
    Znovu zobrazí hlavní nabídku.
    """

    def __init__(self, view, menu_items):
        """
        Vstup:
            view – uživatelské rozhraní
            menu_items – čísla a popisy příkazů

        Výstup:
            Vytvoří příkaz pro opětovné zobrazení nabídky.
        """
        self.view = view
        self.menu_items = menu_items

    def execute(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Zobrazí hlavní nabídku.
        """
        self.view.show_menu(self.menu_items)
        return True


class ChangeConfigurationCommand(Command):
    """
    Ukončí výpočet a vrátí uživatele k výběru scénáře.
    """

    next_action = "configuration"

    def __init__(self, controller, view):
        """
        Vstup:
            controller – řadič plánování
            view – uživatelské rozhraní

        Výstup:
            Vytvoří příkaz pro návrat k výběru konfigurace.
        """
        self.controller = controller
        self.view = view

    def execute(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Bezpečně ukončí aktuální výpočet a vrátí řízení aplikaci.
        """
        self.controller.stop()
        self.view.show_message("Návrat k výběru plánovací konfigurace.")
        return False


class ExitCommand(Command):
    """
    Ukončí aplikaci CLI.
    """

    next_action = "exit"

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
            Ukončí výpočet a vrátí požadavek na ukončení aplikace.
        """
        self.controller.stop()
        self.view.show_message("Aplikace se ukončuje.")
        return False
