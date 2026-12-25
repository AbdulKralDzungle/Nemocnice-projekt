from itertools import combinations

from models import Assignment, Hospital, Schedule


class Solver:

    def __init__(self, hospital, constraints=None):
        """
        Vstup:
            hospital – nemocnice, pro kterou se hledá rozvrh
            constraints – seznam omezení rozvrhu

        Výstup:
            Vytvoří solver s ověřenými údaji.
        """

        self.hospital = hospital
        self.constraints = constraints
        self.solutions_found = 0

    @property
    def hospital(self):
        return self._hospital

    @hospital.setter
    def hospital(self, value):
        if not isinstance(value, Hospital):
            raise TypeError("hospital musí být objekt Hospital.")

        self._hospital = value

    @property
    def constraints(self):
        return list(self._constraints)

    @constraints.setter
    def constraints(self, value):
        self._validate_constraints(value)
        self._constraints = list(value) if value is not None else []

    @property
    def solutions_found(self):
        return self._solutions_found

    @solutions_found.setter
    def solutions_found(self, value):
        if type(value) is not int:
            raise TypeError("Počet řešení musí být celé číslo.")

        if value < 0:
            raise ValueError("Počet řešení nesmí být záporný.")

        self._solutions_found = value

    def _validate_constraints(self, value):
        """
        Vstup:
            value – seznam omezení

        Výstup:
            Ověří, že všechna omezení mají požadované metody.
        """

        if value is None:
            return

        if not isinstance(value, (list, tuple)):
            raise TypeError("constraints musí být seznam nebo tuple.")

        for constraint in value:
            if not callable(getattr(constraint, "is_valid", None)):
                raise TypeError("Každé omezení musí mít metodu is_valid().")

            if not callable(getattr(constraint, "is_complete", None)):
                raise TypeError(
                    "Každé omezení musí mít metodu is_complete()."
                )

    def _validate_solution_limit(self, value):
        """
        Vstup:
            value – maximální počet hledaných řešení

        Výstup:
            Ověří, zda je limit platný.
        """

        if value is None:
            return

        if type(value) is not int:
            raise TypeError("max_solutions musí být celé číslo nebo None.")

        if value <= 0:
            raise ValueError("max_solutions musí být větší než 0.")

    def _validate_control_events(self, resume_event, stop_event):
        """
        Vstup:
            resume_event – událost, která povoluje pokračování výpočtu
            stop_event – událost oznamující požadavek na ukončení

        Výstup:
            Ověří rozhraní předaných řídicích událostí.
        """

        if resume_event is not None:
            if not callable(getattr(resume_event, "wait", None)):
                raise TypeError(
                    "resume_event musí poskytovat metodu wait()."
                )

        if stop_event is not None:
            if not callable(getattr(stop_event, "is_set", None)):
                raise TypeError(
                    "stop_event musí poskytovat metodu is_set()."
                )

    def _limit_reached(self, max_solutions):
        """
        Vstup:
            max_solutions – maximální počet řešení

        Výstup:
            Vrací True, pokud byl dosažen limit.
        """

        return (
            max_solutions is not None
            and self.solutions_found >= max_solutions
        )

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
            Vrací iterátor platných rozvrhů až do dosažení limitu,
            pozastavení nebo ukončení výpočtu.
        """

        self._validate_solution_limit(max_solutions)
        self._validate_control_events(resume_event, stop_event)
        self.solutions_found = 0

        initial_schedule = self._prepare_initial_schedule(initial_schedule)

        if initial_schedule is None:
            return iter(())

        return self._search(
            initial_schedule,
            max_solutions,
            resume_event,
            stop_event
        )

    def _prepare_initial_schedule(self, schedule):
        """
        Vstup:
            schedule – počáteční část rozvrhu

        Výstup:
            Vrací ověřený rozvrh nebo None, pokud porušuje omezení.
        """

        if schedule is None:
            return Schedule()

        if not isinstance(schedule, Schedule):
            raise TypeError("initial_schedule musí být objekt Schedule.")

        if len(schedule.assignments) > len(self.hospital.shifts):
            raise ValueError("Počáteční rozvrh obsahuje příliš mnoho směn.")

        checked_schedule = Schedule()

        for assignment in schedule.assignments:
            if not isinstance(assignment, Assignment):
                raise TypeError("Rozvrh obsahuje neplatné přiřazení.")

            shift_index = len(checked_schedule.assignments)
            expected_shift = self.hospital.shifts[shift_index]

            if assignment.shift is not expected_shift:
                raise ValueError(
                    "Směny v počátečním rozvrhu nejsou ve správném pořadí."
                )

            if len(assignment.doctors) != expected_shift.required_doctors:
                raise ValueError(
                    "Počáteční přiřazení nemá správný počet lékařů."
                )

            for doctor in assignment.doctors:
                if doctor not in self.hospital.doctors:
                    raise ValueError(
                        "Přiřazení obsahuje neznámého lékaře."
                    )

            if not self._is_assignment_valid(checked_schedule, assignment):
                return None

            checked_schedule = Schedule(
                checked_schedule.assignments + [assignment]
            )

        return checked_schedule

    def _search(
        self,
        schedule,
        max_solutions,
        resume_event=None,
        stop_event=None
    ):
        """
        Vstup:
            schedule – dosud sestavený rozvrh
            max_solutions – maximální počet řešení
            resume_event – událost povolující pokračování po pozastavení
            stop_event – událost požadující ukončení hledání

        Výstup:
            Postupně vrací nalezené kompletní rozvrhy.
        """

        if not self._wait_for_resume(resume_event, stop_event):
            return

        if self._limit_reached(max_solutions):
            return

        if len(schedule.assignments) == len(self.hospital.shifts):
            if self._is_schedule_valid(schedule):
                self.solutions_found += 1
                yield schedule

            return

        shift = self.hospital.shifts[len(schedule.assignments)]

        for doctors in combinations(
            self.hospital.doctors,
            shift.required_doctors
        ):
            if not self._wait_for_resume(resume_event, stop_event):
                return

            assignment = Assignment(shift, list(doctors))

            if not self._is_assignment_valid(schedule, assignment):
                continue

            new_schedule = Schedule(
                schedule.assignments + [assignment]
            )

            for solution in self._search(
                new_schedule,
                max_solutions,
                resume_event,
                stop_event
            ):
                yield solution

                if self._limit_reached(max_solutions):
                    return

    def _wait_for_resume(self, resume_event, stop_event):
        """
        Vstup:
            resume_event – událost povolující pokračování po pozastavení
            stop_event – událost požadující ukončení hledání

        Výstup:
            Vrací False při požadavku na ukončení, jinak True.
        """

        if stop_event is not None and stop_event.is_set():
            return False

        if resume_event is not None:
            while not resume_event.wait(0.1):
                if stop_event is not None and stop_event.is_set():
                    return False

        return stop_event is None or not stop_event.is_set()

    def _is_assignment_valid(self, schedule, assignment):
        """
        Vstup:
            schedule – dosud sestavený rozvrh
            assignment – nové přiřazení lékařů

        Výstup:
            Vrací True, pokud nové přiřazení splňuje všechna omezení.
        """

        for constraint in self._constraints:
            if not constraint.is_valid(
                schedule,
                assignment,
                self.hospital
            ):
                return False

        return True

    def _is_schedule_valid(self, schedule):
        """
        Vstup:
            schedule – kompletně sestavený rozvrh

        Výstup:
            Vrací True, pokud je rozvrh kompletní a splňuje všechna omezení.
        """

        if not schedule.is_complete(self.hospital):
            return False

        for constraint in self._constraints:
            if not constraint.is_complete(schedule, self.hospital):
                return False

        return True
