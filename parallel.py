import multiprocessing
import queue
from itertools import combinations

from models import Assignment, Schedule
from solver import Solver


def _parallel_worker(
    worker_id,
    hospital,
    constraints,
    task_queue,
    result_queue,
    resume_event,
    stop_event,
    logger
):
    """
    Vstup:
        worker_id – jednoznačné ID pracovního procesu
        hospital – nemocnice, pro kterou se hledá rozvrh
        constraints – seznam omezení rozvrhu
        task_queue – fronta počátečních kombinací lékařů
        result_queue – fronta výsledků a stavů pracovníků
        resume_event – událost povolující pokračování výpočtu
        stop_event – událost požadující ukončení výpočtu
        logger – logger pro záznam činnosti procesu nebo None

    Výstup:
        Zpracovává přidělené kombinace a odesílá nalezené rozvrhy.
    """

    try:
        result_queue.put(("worker_status", worker_id, "RUNNING"))

        if logger is not None:
            logger.log_worker(worker_id, "Proces spuštěn")

        solver = Solver(hospital, constraints)
        doctors_by_id = {
            doctor.id: doctor for doctor in hospital.doctors
        }

        while not stop_event.is_set():
            doctor_ids = task_queue.get()

            if doctor_ids is None or stop_event.is_set():
                break

            doctors = [
                doctors_by_id[doctor_id]
                for doctor_id in doctor_ids
            ]

            if logger is not None:
                logger.log_worker(
                    worker_id,
                    "Zpracovává kombinaci lékařů pro první směnu"
                )

            assignment = Assignment(hospital.shifts[0], doctors)
            initial_schedule = Schedule([assignment])

            for solution in solver.find_solutions(
                initial_schedule=initial_schedule,
                resume_event=resume_event,
                stop_event=stop_event
            ):
                if stop_event.is_set():
                    break

                result_queue.put(("solution", worker_id, solution))

    except Exception as error:
        error_message = f"{type(error).__name__}: {error}"

        if logger is not None:
            try:
                logger.error(f"Worker {worker_id}: {error_message}")
            except Exception:
                pass

        result_queue.put(("error", worker_id, error_message))

    finally:
        if logger is not None:
            try:
                logger.log_worker(worker_id, "Proces ukončen")
            except Exception:
                pass

        result_queue.put(("worker_status", worker_id, "FINISHED"))
        result_queue.put(("finished", worker_id, None))


class ParallelSolver(Solver):
    """Hledá platné rozvrhy pomocí více samostatných procesů."""

    def __init__(
        self,
        hospital,
        constraints=None,
        worker_count=None,
        logger=None
    ):
        """
        Vstup:
            hospital – nemocnice, pro kterou se hledá rozvrh
            constraints – seznam omezení rozvrhu
            worker_count – počet pracovních procesů z konfigurace
            logger – logger pro záznam činnosti procesů nebo None

        Výstup:
            Vytvoří paralelní solver s ověřenými údaji.
        """

        super().__init__(hospital, constraints)
        self.worker_count = worker_count
        self.logger = logger
        self._worker_statuses = {}
        self._resume_event = None

    @property
    def worker_count(self):
        return self._worker_count

    @worker_count.setter
    def worker_count(self, value):
        if type(value) is not int:
            raise TypeError("worker_count musí být celé číslo.")

        if value <= 0:
            raise ValueError("worker_count musí být větší než 0.")

        self._worker_count = value

    @property
    def logger(self):
        return self._logger

    @logger.setter
    def logger(self, value):
        if value is not None:
            required_methods = ("log_worker", "log_solution", "error")

            for method_name in required_methods:
                if not callable(getattr(value, method_name, None)):
                    raise TypeError(
                        "Logger musí poskytovat metody log_worker(), "
                        "log_solution() a error()."
                    )

            if not hasattr(type(value), "lock"):
                raise TypeError("Logger musí poskytovat vlastnost lock.")

        self._logger = value

    @property
    def worker_statuses(self):
        statuses = dict(self._worker_statuses)

        if self._resume_event is not None and not self._resume_event.is_set():
            for worker_id, status in statuses.items():
                if status in ("STARTING", "RUNNING"):
                    statuses[worker_id] = "PAUSED"

        return statuses

    def find_solutions(
        self,
        max_solutions=None,
        initial_schedule=None,
        resume_event=None,
        stop_event=None
    ):
        """
        Vstup:
            max_solutions – volitelný maximální počet řešení
            initial_schedule – volitelná již sestavená část rozvrhu
            resume_event – událost povolující pokračování po pozastavení
            stop_event – událost požadující ukončení hledání

        Výstup:
            Postupně vrací nalezené platné rozvrhy.
        """

        self._validate_solution_limit(max_solutions)
        self._validate_control_events(resume_event, stop_event)
        self.solutions_found = 0
        self._worker_statuses = {}

        if initial_schedule is not None or not self.hospital.shifts:
            for solution in super().find_solutions(
                max_solutions=max_solutions,
                initial_schedule=initial_schedule,
                resume_event=resume_event,
                stop_event=stop_event
            ):
                if self.logger is not None:
                    self.logger.log_solution(self.solutions_found)

                yield solution

            return

        yield from self._search_parallel(
            max_solutions,
            resume_event,
            stop_event
        )

    def _search_parallel(self, max_solutions, resume_event, stop_event):
        """
        Vstup:
            max_solutions – maximální počet řešení nebo None
            resume_event – událost povolující pokračování výpočtu
            stop_event – událost požadující ukončení výpočtu

        Výstup:
            Rozdělí hledání mezi procesy a vrací jejich výsledky.
        """

        context = multiprocessing.get_context("spawn")
        task_queue = context.Queue()
        result_queue = context.Queue()
        processes = []

        if resume_event is None:
            resume_event = context.Event()
            resume_event.set()

        if stop_event is None:
            stop_event = context.Event()

        if self.logger is not None:
            self.logger.lock = context.Lock()

        self._resume_event = resume_event
        self._worker_statuses = {
            worker_id: "STARTING"
            for worker_id in range(1, self.worker_count + 1)
        }

        finished_workers = set()
        completed_normally = False

        try:
            for worker_id in range(1, self.worker_count + 1):
                process = context.Process(
                    target=_parallel_worker,
                    args=(
                        worker_id,
                        self.hospital,
                        self._constraints,
                        task_queue,
                        result_queue,
                        resume_event,
                        stop_event,
                        self.logger
                    )
                )

                process.start()
                processes.append(process)

            first_shift = self.hospital.shifts[0]

            for doctors in combinations(
                self.hospital.doctors,
                first_shift.required_doctors
            ):
                task_queue.put(tuple(doctor.id for doctor in doctors))

            for _ in processes:
                task_queue.put(None)

            while len(finished_workers) < len(processes):
                try:
                    message_type, worker_id, result = result_queue.get(
                        timeout=0.1
                    )

                except queue.Empty:
                    for process_id, process in enumerate(processes, start=1):
                        if (
                            process.exitcode is not None
                            and process_id not in finished_workers
                        ):
                            self._worker_statuses[process_id] = "ERROR"

                            raise RuntimeError(
                                f"Pracovní proces {process_id} skončil "
                                f"neočekávaně s kódem {process.exitcode}."
                            )

                    continue

                if message_type == "solution":
                    if stop_event.is_set():
                        continue

                    self.solutions_found += 1

                    if self.logger is not None:
                        self.logger.log_solution(self.solutions_found)

                    yield self._restore_solution(result)

                    if self._limit_reached(max_solutions):
                        stop_event.set()
                        resume_event.set()

                elif message_type == "worker_status":
                    self._worker_statuses[worker_id] = result

                elif message_type == "error":
                    self._worker_statuses[worker_id] = "ERROR"
                    stop_event.set()
                    resume_event.set()

                    raise RuntimeError(
                        f"Chyba pracovního procesu {worker_id}: {result}"
                    )

                elif message_type == "finished":
                    finished_workers.add(worker_id)

            completed_normally = True

        finally:
            if not completed_normally:
                stop_event.set()
                resume_event.set()

                for _ in processes:
                    task_queue.put(None)

            for process in processes:
                if process.pid is not None:
                    process.join()
                    process.close()

            task_queue.cancel_join_thread()
            result_queue.cancel_join_thread()
            task_queue.close()
            result_queue.close()

            self._resume_event = None

    def _restore_solution(self, solution):
        """
        Vstup:
            solution – rozvrh vrácený pracovním procesem

        Výstup:
            Vrací rozvrh používající objekty z hlavní nemocnice.
        """

        doctors_by_id = {
            doctor.id: doctor for doctor in self.hospital.doctors
        }

        shifts_by_key = {
            (shift.date, shift.shift_type): shift
            for shift in self.hospital.shifts
        }

        assignments = []

        for result_assignment in solution.assignments:
            shift_key = (
                result_assignment.shift.date,
                result_assignment.shift.shift_type
            )

            if shift_key not in shifts_by_key:
                raise RuntimeError("Výsledek obsahuje neznámou směnu.")

            doctors = []

            for result_doctor in result_assignment.doctors:
                if result_doctor.id not in doctors_by_id:
                    raise RuntimeError(
                        "Výsledek obsahuje neznámého lékaře."
                    )

                doctors.append(doctors_by_id[result_doctor.id])

            assignments.append(
                Assignment(shifts_by_key[shift_key], doctors)
            )

        return Schedule(assignments)
