from itertools import combinations

from models import Assignment, Hospital, Schedule


class Solver:
    """Hledá platné rozvrhy pro zadanou nemocnici."""

    def __init__(self, hospital, constraints=None):
        """
        Vstup: nemocnice a seznam omezení.
        Výstup: vytvořený solver.
        """
        if not isinstance(hospital, Hospital):
            raise TypeError("hospital musí být objekt Hospital.")

        if constraints is None:
            constraints = []

        if not isinstance(constraints, (list, tuple)):
            raise TypeError("constraints musí být seznam nebo tuple.")

        for constraint in constraints:
            if not callable(getattr(constraint, "is_valid", None)):
                raise TypeError("Každé omezení musí mít metodu is_valid().")

            if not callable(getattr(constraint, "is_complete", None)):
                raise TypeError("Každé omezení musí mít metodu is_complete().")

        self.hospital = hospital
        self.constraints = list(constraints)
        self.solutions_found = 0

    def find_solutions(self, max_solutions=None):
        """
        Vstup: volitelný maximální počet nalezených řešení.
        Výstup: postupně vrací nalezené rozvrhy.
        """
        if max_solutions is not None:
            if type(max_solutions) is not int:
                raise TypeError("max_solutions musí být celé číslo nebo None.")

            if max_solutions <= 0:
                raise ValueError("max_solutions musí být větší než 0.")

        self.solutions_found = 0

        return self._search(Schedule(), max_solutions)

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
