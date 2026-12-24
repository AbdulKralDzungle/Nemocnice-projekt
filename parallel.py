import multiprocessing
from itertools import combinations

from models import Assignment, Hospital, Schedule
from solver import Solver


def _parallel_worker(hospital, constraints, task_queue, result_queue):
    """
    Zpracovává úkoly z fronty a posílá nalezená řešení zpět.
    """
    try:
        solver = Solver(hospital, constraints)

        while True:
            doctor_ids = task_queue.get()

            if doctor_ids is None:
                break

            doctors = [
                doctor for doctor in hospital.doctors
                if doctor.id in doctor_ids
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


class ParallelSolver:
    """Hledá rozvrhy pomocí více samostatných procesů."""

    def __init__(self, hospital, constraints=None, worker_count=2):
        """
        Vstup: nemocnice, omezení a počet pracovních procesů.
        Výstup: vytvořený paralelní solver.
        """
        self.hospital = hospital
        self.constraints = constraints
        self.worker_count = worker_count
        self.solutions_found = 0

    @property
    def hospital(self):
        """Vrací nemocnici, pro kterou se hledají rozvrhy."""
        return self._hospital

    @hospital.setter
    def hospital(self, value):
        """Nastaví nemocnici po ověření jejího typu."""
        if not isinstance(value, Hospital):
            raise TypeError("hospital musí být objekt Hospital.")

        self._hospital = value

    @property
    def constraints(self):
        """Vrací kopii seznamu omezení."""
        return list(self._constraints)

    @constraints.setter
    def constraints(self, value):
        """Nastaví a ověří seznam omezení."""
        validator = Solver(self.hospital, value)
        self._constraints = validator.constraints

    @property
    def worker_count(self):
        """Vrací počet pracovních procesů."""
        return self._worker_count

    @worker_count.setter
    def worker_count(self, value):
        """Nastaví počet pracovních procesů."""
        if type(value) is not int:
            raise TypeError("worker_count musí být celé číslo.")

        if value <= 0:
            raise ValueError("worker_count musí být větší než 0.")

        self._worker_count = value

    @property
    def solutions_found(self):
        """Vrací počet nalezených řešení."""
        return self._solutions_found

    @solutions_found.setter
    def solutions_found(self, value):
        """Nastaví počet řešení po ověření jeho hodnoty."""
        if type(value) is not int:
            raise TypeError("Počet řešení musí být celé číslo.")

        if value < 0:
            raise ValueError("Počet řešení nesmí být záporný.")

        self._solutions_found = value

    def find_solutions(self, max_solutions=None):
        """
        Vstup: volitelný maximální počet řešení.
        Výstup: postupně vrací nalezené rozvrhy.
        """
        if max_solutions is not None:
            if type(max_solutions) is not int:
                raise TypeError("max_solutions musí být celé číslo nebo None.")

            if max_solutions <= 0:
                raise ValueError("max_solutions musí být větší než 0.")

        self.solutions_found = 0

        return self._search(max_solutions)

    def _search(self, max_solutions):
        """
        Rozdělí hledání mezi procesy a předává jejich výsledky.
        """
        if not self.hospital.shifts:
            solver = Solver(self.hospital, self.constraints)

            for solution in solver.find_solutions(max_solutions):
                self.solutions_found += 1
                yield solution

            return

        first_shift = self.hospital.shifts[0]

        task_count = sum(
            1 for _ in combinations(
                self.hospital.doctors,
                first_shift.required_doctors
            )
        )

        if task_count == 0:
            return

        process_count = min(self.worker_count, task_count)

        context = multiprocessing.get_context()
        task_queue = context.Queue()
        result_queue = context.Queue()

        processes = []
        all_workers_finished = False

        try:
            for _ in range(process_count):
                process = context.Process(
                    target=_parallel_worker,
                    args=(
                        self.hospital,
                        self.constraints,
                        task_queue,
                        result_queue
                    )
                )

                process.start()
                processes.append(process)

            for doctors in combinations(
                self.hospital.doctors,
                first_shift.required_doctors
            ):
                doctor_ids = tuple(doctor.id for doctor in doctors)
                task_queue.put(doctor_ids)

            for _ in processes:
                task_queue.put(None)

            finished_workers = 0

            while finished_workers < process_count:
                message_type, result = result_queue.get()

                if message_type == "solution":
                    self.solutions_found += 1
                    yield self._restore_solution(result)

                    if max_solutions is not None:
                        if self.solutions_found >= max_solutions:
                            return

                elif message_type == "error":
                    raise RuntimeError(
                        f"Chyba pracovního procesu: {result}"
                    )

                elif message_type == "finished":
                    finished_workers += 1

            all_workers_finished = True

        finally:
            if not all_workers_finished:
                for process in processes:
                    if process.is_alive():
                        process.terminate()

            for process in processes:
                process.join()

            task_queue.cancel_join_thread()
            task_queue.close()

            result_queue.cancel_join_thread()
            result_queue.close()

    def _restore_solution(self, solution):
        """
        Obnoví nalezený rozvrh pomocí objektů z hlavní nemocnice.
        """
        assignments = []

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

            doctor_ids = {
                doctor.id for doctor in result_assignment.doctors
            }

            doctors = [
                doctor for doctor in self.hospital.doctors
                if doctor.id in doctor_ids
            ]

            if len(doctors) != len(doctor_ids):
                raise RuntimeError("Výsledek obsahuje neznámého lékaře.")

            assignments.append(Assignment(shift, doctors))

        return Schedule(assignments)
