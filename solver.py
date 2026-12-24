from itertools import combinations
from models import Assignment, Hospital, Schedule


class Solver:
    """Hledá platné rozvrhy pro zadanou nemocnici."""

    def __init__(self, hospital, constraints=None):
        """
        Vstup: nemocnice a seznam omezení.
        Výstup: vytvořený solver.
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
        if value is None:
            value = []

        if not isinstance(value, (list, tuple)):
            raise TypeError("constraints musí být seznam nebo tuple.")

        for constraint in value:
            if not callable(getattr(constraint, "is_valid", None)):
                raise TypeError("Každé omezení musí mít metodu is_valid().")

            if not callable(getattr(constraint, "is_complete", None)):
                raise TypeError("Každé omezení musí mít metodu is_complete().")

        self._constraints = list(value)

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

    def find_solutions(self, max_solutions=None, initial_schedule=None):
        """
        Vstup: volitelný limit řešení a počáteční část rozvrhu.
        Výstup: postupně vrací nalezené rozvrhy.
        """
        if max_solutions is not None:
            if type(max_solutions) is not int:
                raise TypeError("max_solutions musí být celé číslo nebo None.")

            if max_solutions <= 0:
                raise ValueError("max_solutions musí být větší než 0.")

        if initial_schedule is None:
            initial_schedule = Schedule()

        if not isinstance(initial_schedule, Schedule):
            raise TypeError("initial_schedule musí být objekt Schedule.")

        self.solutions_found = 0

        if len(initial_schedule.assignments) > len(self.hospital.shifts):
            raise ValueError("Počáteční rozvrh obsahuje příliš mnoho směn.")

        checked_schedule = Schedule()

        for assignment in initial_schedule.assignments:
            if not isinstance(assignment, Assignment):
                raise TypeError("Rozvrh obsahuje neplatné přiřazení.")

            expected_shift = self.hospital.shifts[
                len(checked_schedule.assignments)
            ]

            if assignment.shift is not expected_shift:
                raise ValueError("Směny v počátečním rozvrhu nejsou ve správném pořadí.")

            if len(assignment.doctors) != expected_shift.required_doctors:
                raise ValueError("Počáteční přiřazení nemá správný počet lékařů.")

            for doctor in assignment.doctors:
                if doctor not in self.hospital.doctors:
                    raise ValueError("Přiřazení obsahuje neznámého lékaře.")

            if not self._is_assignment_valid(checked_schedule, assignment):
                return iter(())

            checked_schedule = Schedule(
                checked_schedule.assignments + [assignment]
            )

        return self._search(checked_schedule, max_solutions)


    def _search(self, schedule, max_solutions):
        """
        Prohledává možné přiřazení lékařů ke směnám.
        """
        if max_solutions is not None:
            if self.solutions_found >= max_solutions:
                return

        if len(schedule.assignments) == len(self.hospital.shifts):
            if not schedule.is_complete(self.hospital):
                return

            for constraint in self.constraints:
                if not constraint.is_complete(schedule, self.hospital):
                    return

            self.solutions_found += 1
            yield schedule
            return

        shift = self.hospital.shifts[len(schedule.assignments)]

        for doctors in combinations(
            self.hospital.doctors,
            shift.required_doctors
        ):
            assignment = Assignment(shift, list(doctors))

            if not self._is_assignment_valid(schedule, assignment):
                continue

            new_schedule = Schedule(
                schedule.assignments + [assignment]
            )

            for solution in self._search(new_schedule, max_solutions):
                yield solution

                if max_solutions is not None:
                    if self.solutions_found >= max_solutions:
                        return

    def _is_assignment_valid(self, schedule, assignment):
        """
        Ověří, zda nové přiřazení splňuje všechna omezení.
        """
        for constraint in self.constraints:
            if not constraint.is_valid(
                schedule,
                assignment,
                self.hospital
            ):
                return False

        return True
