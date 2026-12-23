
from itertools import combinations

from models import Assignment, Schedule, Hospital


class Solver:

    def __init__(self, hospital, constraints):
        """
        Vstup:
            hospital – nemocnice s lékaři a plánovanými směnami
            constraints – seznam pravidel pro kontrolu rozpisu

        Výstup:
            Vytvoří solver pro hledání platných rozpisů.
        """

        if not isinstance(hospital, Hospital):
            raise TypeError("Musí být zadána platná nemocnice.")

        if not isinstance(constraints, list):
            raise TypeError("Pravidla musí být zadána jako seznam.")

        self.hospital = hospital
        self.constraints = constraints
        self.solutions_found = 0

    def find_solutions(self, max_solutions=None):
        """
        Vstup:
            max_solutions – maximální počet hledaných řešení,
                            None znamená všechna řešení.

        Výstup:
            Postupně vrací nalezené platné rozpisy.
        """

        if max_solutions is not None:
            if type(max_solutions) is not int or max_solutions < 1:
                raise ValueError("Počet řešení musí být kladné celé číslo.")

        self.solutions_found = 0

        empty_schedule = Schedule()

        yield from self._search(empty_schedule, max_solutions)

    def _search(self, schedule, max_solutions):
        """
        Vstup:
            schedule – aktuálně vytvořená část rozpisu
            max_solutions – maximální počet hledaných řešení

        Výstup:
            Postupně vrací rozpisy, které splňují všechna pravidla.
        """

        if (
            max_solutions is not None
            and self.solutions_found >= max_solutions
        ):
            return

        # Jsou-li obsazeny všechny směny, zkontrolujeme celý rozpis.
        if len(schedule.assignments) == len(self.hospital.shifts):

            if not schedule.is_complete(self.hospital):
                return

            for constraint in self.constraints:
                if not constraint.is_complete(schedule, self.hospital):
                    return

            self.solutions_found += 1
            yield schedule
            return

        # Vybereme další směnu podle pořadí v nemocnici.
        shift = self.hospital.shifts[len(schedule.assignments)]

        # Vyzkoušíme všechny možné kombinace lékařů pro směnu.
        for doctors in combinations(
            self.hospital.doctors,
            shift.required_doctors
        ):
            assignment = Assignment(shift, list(doctors))

            # Ověříme, jestli nové přiřazení neporušuje pravidla.
            valid = True

            for constraint in self.constraints:
                if not constraint.is_valid(
                    schedule,
                    assignment,
                    self.hospital
                ):
                    valid = False
                    break

            if not valid:
                continue

            # Vytvoříme nový rozpis s přidanou směnou.
            new_schedule = Schedule(
                schedule.assignments + [assignment]
            )

            yield from self._search(new_schedule, max_solutions)

