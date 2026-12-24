import multiprocessing
from itertools import combinations

from models import Assignment, Schedule
from solver import Solver


def _parallel_worker(hospital, constraints, task_queue, result_queue):
    """
    Vstup:
        hospital – nemocnice
        constraints – seznam omezení
        task_queue – fronta úkolů
        result_queue – fronta výsledků

    Výstup:
        Zpracovává úkoly a posílá nalezené rozvrhy do výsledkové fronty.
    """
    try:
        solver = Solver(hospital, constraints)

        doctors_by_id = {
            doctor.id: doctor for doctor in hospital.doctors
        }

        while True:
            doctor_ids = task_queue.get()

            if doctor_ids is None:
                break

            doctors = [
                doctors_by_id[doctor_id]
                for doctor_id in doctor_ids
            ]

            assignment = Assignment(hospital.shifts[0], doctors)
            initial_schedule = Schedule([assignment])

            for solution in solver.find_solutions(
                initial_schedule=initial_schedule
            ):
                result_queue.put(("solution", solution))

    except Exception as error:
        result_queue.put(
            ("error", f"{type(error).__name__}: {error}")
        )

    finally:
        result_queue.put(("finished", None))


class ParallelSolver(Solver):
    """Hledá platné rozvrhy pomocí více procesů."""

    def __init__(self, hospital, constraints=None, worker_count=2):
        """
        Vstup:
            hospital – nemocnice, pro kterou se hledá rozvrh
            constraints – seznam omezení rozvrhu
            worker_count – počet pracovních procesů

        Výstup:
            Vytvoří paralelní solver s ověřenými údaji.
        """
        super().__init__(hospital, constraints)
        self.worker_count = worker_count

    @property
    def worker_count(self):
        """Vrací počet pracovních procesů."""
        return self._worker_count

    @worker_count.setter
    def worker_count(self, value):
        """Nastaví počet pracovních procesů po ověření hodnoty."""
        if type(value) is not int:
            raise TypeError("worker_count musí být celé číslo.")

        if value <= 0:
            raise ValueError("worker_count musí být větší než 0.")

        self._worker_count = value

    def find_solutions(self, max_solutions=None):
        """
        Vstup:
            max_solutions – volitelný maximální počet řešení

        Výstup:
            Postupně vrací nalezené platné rozvrhy.
        """
        self._validate_solution_limit(max_solutions)
        self.solutions_found = 0

        return self._search_parallel(max_solutions)

    def _search_parallel(self, max_solutions):
        """
        Vstup:
            max_solutions – maximální počet řešení

        Výstup:
            Rozdělí hledání mezi procesy a vrací jejich výsledky.
        """
        if not self.hospital.shifts:
            solver = Solver(self.hospital, self.constraints)

            for solution in solver.find_solutions(max_solutions):
                self.solutions_found += 1
                yield solution

            return

        context = multiprocessing.get_context()
        task_queue = context.Queue()
        result_queue = context.Queue()

        processes = []

        try:
            self._start_workers(
                context,
                task_queue,
                result_queue,
                processes
            )

            self._add_tasks(task_queue)

            for _ in processes:
                task_queue.put(None)

            finished_workers = 0

            while finished_workers < len(processes):
                message_type, result = result_queue.get()

                if message_type == "solution":
                    self.solutions_found += 1
                    yield self._restore_solution(result)

                    if self._limit_reached(max_solutions):
                        return

                elif message_type == "error":
                    raise RuntimeError(
                        f"Chyba pracovního procesu: {result}"
                    )

                elif message_type == "finished":
                    finished_workers += 1

        finally:
            self._stop_workers(processes)
            self._close_queues(task_queue, result_queue)

    def _start_workers(
        self,
        context,
        task_queue,
        result_queue,
        processes
    ):
        """
        Vstup:
            context – kontext multiprocessing
            task_queue – fronta úkolů
            result_queue – fronta výsledků
            processes – seznam pracovních procesů

        Výstup:
            Spustí nastavený počet pracovních procesů.
        """
        for _ in range(self.worker_count):
            process = context.Process(
                target=_parallel_worker,
                args=(
                    self.hospital,
                    self._constraints,
                    task_queue,
                    result_queue
                )
            )

            process.start()
            processes.append(process)

    def _add_tasks(self, task_queue):
        """
        Vstup:
            task_queue – fronta úkolů

        Výstup:
            Vloží do fronty všechny kombinace lékařů pro první směnu.
        """
        first_shift = self.hospital.shifts[0]

        for doctors in combinations(
            self.hospital.doctors,
            first_shift.required_doctors
        ):
            doctor_ids = tuple(doctor.id for doctor in doctors)
            task_queue.put(doctor_ids)

    def _stop_workers(self, processes):
        """
        Vstup:
            processes – seznam pracovních procesů

        Výstup:
            Ukončí běžící procesy a počká na jejich dokončení.
        """
        for process in processes:
            if process.is_alive():
                process.terminate()

        for process in processes:
            if process.pid is not None:
                process.join()

    def _close_queues(self, task_queue, result_queue):
        """
        Vstup:
            task_queue – fronta úkolů
            result_queue – fronta výsledků

        Výstup:
            Uzavře použité fronty.
        """
        task_queue.cancel_join_thread()
        result_queue.cancel_join_thread()

        task_queue.close()
        result_queue.close()

    def _restore_solution(self, solution):
        """
        Vstup:
            solution – rozvrh vrácený pracovním procesem

        Výstup:
            Vrací rozvrh používající objekty z hlavní nemocnice.
        """
        assignments = []

        doctors_by_id = {
            doctor.id: doctor for doctor in self.hospital.doctors
        }

        for result_assignment in solution.assignments:
            shift = None

            for hospital_shift in self.hospital.shifts:
                if (
                    hospital_shift.date == result_assignment.shift.date
                    and hospital_shift.shift_type
                    == result_assignment.shift.shift_type
                ):
                    shift = hospital_shift
                    break

            if shift is None:
                raise RuntimeError("Výsledek obsahuje neznámou směnu.")

            doctors = []

            for result_doctor in result_assignment.doctors:
                if result_doctor.id not in doctors_by_id:
                    raise RuntimeError(
                        "Výsledek obsahuje neznámého lékaře."
                    )

                doctors.append(doctors_by_id[result_doctor.id])

            assignments.append(Assignment(shift, doctors))

        return Schedule(assignments)
