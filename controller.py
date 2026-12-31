import multiprocessing
import threading
import time

from config import validate_configuration
from models import Hospital, RunStatus, SearchConfig, SearchMode
from parallel import ParallelSolver


class SchedulerController:

    def __init__(self, hospital, config, constraints=None, logger=None):
        """
        Vstup:
            hospital – nemocnice, pro kterou se vytváří rozpis
            config – nastavení režimu a počtu pracovních procesů
            constraints – seznam pravidel plánování
            logger – logger pro záznam průběhu výpočtu

        Výstup:
            Vytvoří řadič pro spuštění a ovládání plánování.
        """

        self.hospital = hospital
        self.config = config
        self.constraints = constraints
        self.logger = logger

        self._state_lock = threading.RLock()
        self._status = RunStatus.IDLE
        self._results = []
        self._solutions_found = 0
        self._termination_reason = None
        self._elapsed_before_start = 0.0
        self._active_started_at = None
        self._timeout_reached = False
        self._user_stop_requested = False

        self._solver = None
        self._search_thread = None
        self._timeout_thread = None
        self._resume_event = None
        self._stop_event = None
        self._finished_event = threading.Event()
        self._finished_event.set()
        self._timeout_cancel_event = threading.Event()

    @property
    def hospital(self):
        return self._hospital

    @hospital.setter
    def hospital(self, value):
        if not isinstance(value, Hospital):
            raise TypeError("hospital musí být objekt Hospital.")

        self._hospital = value

    @property
    def config(self):
        return self._config

    @config.setter
    def config(self, value):
        if not isinstance(value, SearchConfig):
            raise TypeError("config musí být objekt SearchConfig.")

        self._config = value

    @property
    def constraints(self):
        return list(self._constraints)

    @constraints.setter
    def constraints(self, value):
        if value is None:
            value = []

        if not isinstance(value, (list, tuple)):
            raise TypeError("constraints musí být seznam nebo tuple.")

        for constraint in value:
            if not callable(getattr(constraint, "is_valid", None)):
                raise TypeError("Každé omezení musí mít metodu is_valid().")

            if not callable(getattr(constraint, "is_complete", None)):
                raise TypeError(
                    "Každé omezení musí mít metodu is_complete()."
                )

        self._constraints = list(value)

    @property
    def logger(self):
        return self._logger

    @logger.setter
    def logger(self, value):
        if value is not None:
            required_methods = (
                "info",
                "warning",
                "error",
                "log_worker",
                "log_solution"
            )

            for method_name in required_methods:
                if not callable(getattr(value, method_name, None)):
                    raise TypeError(
                        "Logger neposkytuje všechny požadované metody."
                    )

            if not hasattr(type(value), "lock"):
                raise TypeError("Logger musí poskytovat vlastnost lock.")

        self._logger = value

    @property
    def status(self):
        return self._status

    @property
    def results(self):
        with self._state_lock:
            return list(self._results)

    @property
    def worker_statuses(self):
        with self._state_lock:
            if self._solver is None:
                return {}

            statuses = getattr(self._solver, "worker_statuses", {})
            return dict(statuses)

    @property
    def termination_reason(self):
        return self._termination_reason

    @property
    def elapsed_seconds(self):
        with self._state_lock:
            return self._get_elapsed_seconds()

    def _get_elapsed_seconds(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Vrátí dobu aktivního výpočtu bez času stráveného pauzou.
        """
        elapsed = self._elapsed_before_start

        if self._active_started_at is not None:
            elapsed += time.monotonic() - self._active_started_at

        return elapsed

    def _pause_timer(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Uloží dosavadní aktivní dobu a zastaví měření času.
        """
        if self._active_started_at is None:
            return

        self._elapsed_before_start = self._get_elapsed_seconds()
        self._active_started_at = None

    def start(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Zahájí nový výpočet na pozadí podle aktuální konfigurace.
        """

        with self._state_lock:
            if self._status in (RunStatus.RUNNING, RunStatus.PAUSED):
                raise RuntimeError("Výpočet již běží.")

            if not validate_configuration(self.hospital, self.config):
                raise ValueError("Konfigurace nemocnice není platná.")

            context = multiprocessing.get_context("spawn")

            self._resume_event = context.Event()
            self._resume_event.set()

            self._stop_event = context.Event()
            self._finished_event = threading.Event()
            self._timeout_cancel_event = threading.Event()

            self._results = []
            self._solutions_found = 0
            self._termination_reason = None
            self._timeout_reached = False
            self._user_stop_requested = False

            self._elapsed_before_start = 0.0
            self._active_started_at = None

            self._solver = self._create_solver()
            self._active_started_at = time.monotonic()
            self._status = RunStatus.RUNNING

            self._search_thread = threading.Thread(
                target=self._run_search,
                name="scheduler-search",
                daemon=True
            )

            self._search_thread.start()

    def pause(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Pozastaví výpočet a zachová jeho dosavadní stav.
        """

        with self._state_lock:
            if self._status != RunStatus.RUNNING:
                raise RuntimeError("Pozastavit lze pouze běžící výpočet.")

            self._pause_timer()
            self._resume_event.clear()
            self._status = RunStatus.PAUSED

            self._log_info("Výpočet byl pozastaven.")

    def resume(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Obnoví pozastavený výpočet.
        """

        with self._state_lock:
            if self._status != RunStatus.PAUSED:
                raise RuntimeError("Obnovit lze pouze pozastavený výpočet.")

            self._active_started_at = time.monotonic()
            self._resume_event.set()
            self._status = RunStatus.RUNNING

            self._log_info("Výpočet byl obnoven.")

    def restart(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Ukončí aktuální výpočet a spustí nový od začátku.
        """

        self.stop()
        self.start()

    def stop(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Požádá o ukončení výpočtu a počká na skončení workerů.
        """

        with self._state_lock:
            if self._status in (RunStatus.RUNNING, RunStatus.PAUSED):
                self._user_stop_requested = True
                self._stop_event.set()
                self._resume_event.set()

                self._log_info("Bylo požádáno o ukončení výpočtu.")

            search_thread = self._search_thread

        if (
            search_thread is not None
            and search_thread is not threading.current_thread()
        ):
            search_thread.join()

    def wait(self, timeout=None):
        """
        Vstup:
            timeout – maximální doba čekání v sekundách nebo None

        Výstup:
            Vrací True po dokončení výpočtu, jinak False.
        """

        if timeout is not None:
            if isinstance(timeout, bool) or not isinstance(
                timeout,
                (int, float)
            ):
                raise TypeError("timeout musí být číslo nebo None.")

            if timeout < 0:
                raise ValueError("timeout nesmí být záporný.")

        return self._finished_event.wait(timeout)

    def get_status(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Vrací stav výpočtu, počet řešení, stavy workerů a dobu běhu.
        """

        with self._state_lock:
            return {
                "status": self._status.name,
                "solutions_found": self._solutions_found,
                "workers": self.worker_statuses,
                "elapsed_seconds": self.elapsed_seconds,
                "termination_reason": self._termination_reason
            }

    def get_results(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Vrací kopii seznamu dosud nalezených rozvrhů.
        """

        return self.results

    def get_solution_count(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Vrací počet dosud nalezených rozvrhů.
        """

        with self._state_lock:
            return self._solutions_found

    def _create_solver(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Vytvoří paralelní solver podle aktuální konfigurace.
        """

        return ParallelSolver(
            self.hospital,
            self.constraints,
            self.config.worker_count,
            self.logger
        )

    def _run_search(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Spustí hledání, ukládá výsledky a nastaví konečný stav běhu.
        """

        error = None

        try:
            self._log_info("Výpočet byl zahájen.")

            if self.config.mode == SearchMode.TIMEOUT:
                self._timeout_thread = threading.Thread(
                    target=self._watch_timeout,
                    args=(self.config.timeout_seconds,),
                    name="scheduler-timeout",
                    daemon=True
                )

                self._timeout_thread.start()

            max_solutions = None

            if self.config.mode == SearchMode.LIMIT:
                max_solutions = self.config.solution_limit

            for solution in self._solver.find_solutions(
                max_solutions=max_solutions,
                resume_event=self._resume_event,
                stop_event=self._stop_event
            ):
                with self._state_lock:
                    self._results.append(solution)
                    self._solutions_found += 1

        except Exception as caught_error:
            error = caught_error

        finally:
            try:
                self._finish_run(error)
            finally:
                self._timeout_cancel_event.set()

                if (
                    self._timeout_thread is not None
                    and self._timeout_thread is not threading.current_thread()
                ):
                    self._timeout_thread.join()

                self._finished_event.set()

    def _watch_timeout(self, timeout_seconds):
        """
        Vstup:
            timeout_seconds – maximální délka výpočtu v sekundách

        Výstup:
            Po uplynutí aktivního časového limitu ukončí hledání.
        """

        while not self._timeout_cancel_event.is_set():
            if not self._resume_event.wait(0.05):
                continue

            with self._state_lock:
                if self._status != RunStatus.RUNNING:
                    continue

                remaining = timeout_seconds - self._get_elapsed_seconds()

                if remaining <= 0:
                    self._timeout_reached = True
                    self._stop_event.set()
                    self._resume_event.set()
                    self._log_warning(
                        "Byl dosažen časový limit výpočtu."
                    )
                    return

            if self._timeout_cancel_event.wait(min(remaining, 0.05)):
                return

    def _finish_run(self, error):
        """
        Vstup:
            error – případná chyba vzniklá během hledání

        Výstup:
            Nastaví konečný stav výpočtu a zaznamená jeho ukončení.
        """

        with self._state_lock:
            self._pause_timer()

            if error is not None:
                self._status = RunStatus.FAILED
                self._termination_reason = (
                    f"{type(error).__name__}: {error}"
                )

                self._log_error(self._termination_reason)

            elif self._limit_reached():
                self._status = RunStatus.COMPLETED
                self._termination_reason = "SOLUTION_LIMIT_REACHED"

            elif self._timeout_reached:
                self._status = RunStatus.STOPPED
                self._termination_reason = "TIMEOUT_REACHED"

            elif self._user_stop_requested:
                self._status = RunStatus.STOPPED
                self._termination_reason = "USER_STOPPED"

            else:
                self._status = RunStatus.COMPLETED
                self._termination_reason = "SEARCH_EXHAUSTED"

            self._log_info(
                f"Výpočet ukončen: {self._status.name}. "
                f"Nalezeno řešení: {self._solutions_found}."
            )

    def _limit_reached(self):
        """
        Vstup:
            Bez vstupních parametrů.

        Výstup:
            Vrací True, pokud byl dosažen nakonfigurovaný limit řešení.
        """

        return (
            self.config.mode == SearchMode.LIMIT
            and self._solutions_found >= self.config.solution_limit
        )

    def _log_info(self, message):
        if self.logger is not None:
            self.logger.info(message)

    def _log_warning(self, message):
        if self.logger is not None:
            self.logger.warning(message)

    def _log_error(self, message):
        if self.logger is not None:
            self.logger.error(message)
