
from datetime import date, timedelta

from models import Assignment, Hospital, Schedule, ShiftType


def _validate_schedule(schedule, hospital):
    if not isinstance(schedule, Schedule):
        raise TypeError("Musí být zadán platný rozpis.")

    if not isinstance(hospital, Hospital):
        raise TypeError("Musí být zadána platná nemocnice.")


def _validate_context(schedule, assignment, hospital):
    _validate_schedule(schedule, hospital)

    if not isinstance(assignment, Assignment):
        raise TypeError("Musí být zadáno platné přiřazení.")

    hospital_doctor_ids = {doctor.id for doctor in hospital.doctors}

    for doctor in assignment.doctors:
        if doctor.id not in hospital_doctor_ids:
            raise ValueError("Přiřazení obsahuje lékaře, který není v nemocnici.")


def _validate_known_doctors(hospital, doctor_ids):
    hospital_doctor_ids = {doctor.id for doctor in hospital.doctors}

    for doctor_id in doctor_ids:
        if doctor_id not in hospital_doctor_ids:
            raise ValueError(
                f"Pravidlo odkazuje na neexistujícího lékaře s ID {doctor_id}."
            )


def _get_all_assignments(schedule, additional_assignment=None):
    assignments = schedule.assignments.copy()

    if (
        additional_assignment is not None
        and additional_assignment not in assignments
    ):
        assignments.append(additional_assignment)

    return assignments


def _get_doctor_assignments(assignments, doctor_id):
    result = []

    for assignment in assignments:
        for doctor in assignment.doctors:
            if doctor.id == doctor_id:
                result.append(assignment)
                break

    return result


def _validate_positive_integer(value, field_name):
    if type(value) is not int or value < 1:
        raise ValueError(f"{field_name} musí být kladné celé číslo.")


def _validate_number_mapping(value, field_name):
    if not isinstance(value, dict):
        raise TypeError(f"{field_name} musí být slovník.")

    result = {}

    for doctor_id, number in value.items():
        _validate_positive_integer(doctor_id, "ID lékaře")
        _validate_positive_integer(number, field_name)
        result[doctor_id] = number

    return result


def _normalize_pairs(value, field_name):
    if value is None:
        return set()

    if not isinstance(value, (set, list, tuple)):
        raise TypeError(f"{field_name} musí být množina nebo seznam dvojic.")

    result = set()

    for pair in value:
        if not isinstance(pair, (set, list, tuple)) or len(pair) != 2:
            raise ValueError(f"{field_name} musí obsahovat dvojice ID lékařů.")

        first_id, second_id = pair

        _validate_positive_integer(first_id, "ID lékaře")
        _validate_positive_integer(second_id, "ID lékaře")

        if first_id == second_id:
            raise ValueError("Dvojice nesmí obsahovat stejné ID dvakrát.")

        result.add(tuple(sorted((first_id, second_id))))

    return result


class AvailabilityConstraint:
    """
    Kontroluje dostupnost lékařů a povolené typy směn.
    """

    def __init__(self, date_shift_restrictions=None):
        """
        Vstup:
            date_shift_restrictions – slovník s omezeními konkrétních lékařů
                                     pro konkrétní data

        Výstup:
            Vytvoří pravidlo kontroly dostupnosti.
        """

        if date_shift_restrictions is None:
            date_shift_restrictions = {}

        if not isinstance(date_shift_restrictions, dict):
            raise TypeError("Omezení podle data musí být slovník.")

        self.date_shift_restrictions = {}

        for key, allowed_types in date_shift_restrictions.items():
            if not isinstance(key, tuple) or len(key) != 2:
                raise ValueError(
                    "Klíčem omezení musí být dvojice (ID lékaře, datum)."
                )

            doctor_id, restriction_date = key

            _validate_positive_integer(doctor_id, "ID lékaře")

            if not isinstance(restriction_date, str):
                raise TypeError("Datum omezení musí být text.")

            try:
                parsed_date = date.fromisoformat(restriction_date)
            except ValueError:
                raise ValueError("Datum musí být ve formátu YYYY-MM-DD.")

            if parsed_date.isoformat() != restriction_date:
                raise ValueError("Datum musí být ve formátu YYYY-MM-DD.")

            if not isinstance(allowed_types, set):
                raise TypeError("Povolené typy směn musí být množina.")

            if not all(
                isinstance(item, ShiftType) for item in allowed_types
            ):
                raise TypeError("Povolené typy musí obsahovat ShiftType.")

            self.date_shift_restrictions[key] = allowed_types.copy()

    def is_valid(self, schedule, assignment, hospital):
        """
        Vstup:
            schedule – dosavadní rozpis
            assignment – nové přiřazení
            hospital – nemocnice

        Výstup:
            True, pokud jsou všichni přiřazení lékaři dostupní.
        """

        _validate_context(schedule, assignment, hospital)

        for doctor in assignment.doctors:
            if assignment.shift.date in doctor.unavailable_days:
                return False

            if assignment.shift.shift_type not in doctor.allowed_shift_types:
                return False

            key = (doctor.id, assignment.shift.date)
            allowed_types = self.date_shift_restrictions.get(key)

            if (
                allowed_types is not None
                and assignment.shift.shift_type not in allowed_types
            ):
                return False

        return True

    def is_complete(self, schedule, hospital):
        """
        Vstup:
            schedule – hotový rozpis
            hospital – nemocnice

        Výstup:
            True, pokud všechny směny respektují dostupnost lékařů.
        """

        _validate_schedule(schedule, hospital)

        if not schedule.is_complete(hospital):
            return False

        for assignment in schedule.assignments:
            if not self.is_valid(schedule, assignment, hospital):
                return False

        return True


class QualificationConstraint:
    """
    Kontroluje, zda jsou na směnách zastoupeny požadované kvalifikace.
    """

    def is_valid(self, schedule, assignment, hospital):
        """
        Vstup:
            schedule – dosavadní rozpis
            assignment – nové přiřazení
            hospital – nemocnice

        Výstup:
            True, pokud tým splňuje kvalifikační požadavky směny.
        """

        _validate_context(schedule, assignment, hospital)

        available_qualifications = set()

        for doctor in assignment.doctors:
            available_qualifications.update(doctor.qualifications)

        required_qualifications = assignment.shift.required_qualifications

        return required_qualifications.issubset(available_qualifications)

    def is_complete(self, schedule, hospital):
        """
        Vstup:
            schedule – hotový rozpis
            hospital – nemocnice

        Výstup:
            True, pokud všechny směny splňují požadované kvalifikace.
        """

        _validate_schedule(schedule, hospital)

        if not schedule.is_complete(hospital):
            return False

        for assignment in schedule.assignments:
            if not self.is_valid(schedule, assignment, hospital):
                return False

        return True


class WorkloadConstraint:
    """
    Kontroluje minimální a maximální počet služeb lékařů.
    """

    def __init__(self, weekly_min_day_shifts=None):
        """
        Vstup:
            weekly_min_day_shifts – slovník ID lékaře a minimálního počtu
                                   denních služeb za každý týden

        Výstup:
            Vytvoří pravidlo kontroly pracovního zatížení.
        """

        if weekly_min_day_shifts is None:
            weekly_min_day_shifts = {}

        self.weekly_min_day_shifts = _validate_number_mapping(
            weekly_min_day_shifts,
            "Minimální počet denních služeb za týden"
        )

    def is_valid(self, schedule, assignment, hospital):
        """
        Vstup:
            schedule – dosavadní rozpis
            assignment – nové přiřazení
            hospital – nemocnice

        Výstup:
            True, pokud nové přiřazení nepřekročí maximální počet služeb.
        """

        _validate_context(schedule, assignment, hospital)

        assignments = _get_all_assignments(schedule, assignment)

        for doctor in assignment.doctors:
            doctor_assignments = _get_doctor_assignments(
                assignments,
                doctor.id
            )

            if (
                doctor.max_shifts is not None
                and len(doctor_assignments) > doctor.max_shifts
            ):
                return False

        return True

    def is_complete(self, schedule, hospital):
        """
        Vstup:
            schedule – hotový rozpis
            hospital – nemocnice

        Výstup:
            True, pokud všichni lékaři splňují své limity služeb.
        """

        _validate_schedule(schedule, hospital)

        if not schedule.is_complete(hospital):
            return False

        for assignment in schedule.assignments:
            _validate_context(schedule, assignment, hospital)

        _validate_known_doctors(
            hospital,
            self.weekly_min_day_shifts.keys()
        )

        for doctor in hospital.doctors:
            doctor_assignments = _get_doctor_assignments(
                schedule.assignments,
                doctor.id
            )

            if len(doctor_assignments) < doctor.min_shifts:
                return False

            if (
                doctor.max_shifts is not None
                and len(doctor_assignments) > doctor.max_shifts
            ):
                return False

        weeks = set()

        for shift in hospital.shifts:
            parsed_date = date.fromisoformat(shift.date)
            week = parsed_date.isocalendar()[:2]
            weeks.add(week)

        for doctor_id, minimum in self.weekly_min_day_shifts.items():
            for week in weeks:
                count = 0

                for assignment in schedule.assignments:
                    if (
                        assignment.shift.shift_type != ShiftType.DAY
                        or date.fromisoformat(
                            assignment.shift.date
                        ).isocalendar()[:2] != week
                    ):
                        continue

                    for doctor in assignment.doctors:
                        if doctor.id == doctor_id:
                            count += 1
                            break

                if count < minimum:
                    return False

        return True


class RestConstraint:
    """
    Kontroluje počet služeb za den a pravidla odpočinku.
    """

    def __init__(
        self,
        prevent_night_to_day=False,
        max_consecutive_work_days=None,
        max_consecutive_night_shifts=None,
        max_shifts_per_day=1
    ):
        """
        Vstup:
            prevent_night_to_day – zákaz denní směny po noční
            max_consecutive_work_days – maximální počet po sobě jdoucích
                                       pracovních dní podle ID lékaře
            max_consecutive_night_shifts – maximální počet po sobě jdoucích
                                          nočních směn podle ID lékaře
            max_shifts_per_day – maximální počet směn jednoho lékaře za den

        Výstup:
            Vytvoří pravidlo kontroly odpočinku.
        """

        if type(prevent_night_to_day) is not bool:
            raise TypeError("prevent_night_to_day musí být True nebo False.")

        _validate_positive_integer(
            max_shifts_per_day,
            "Maximální počet služeb za den"
        )

        if max_consecutive_work_days is None:
            max_consecutive_work_days = {}

        if max_consecutive_night_shifts is None:
            max_consecutive_night_shifts = {}

        self.prevent_night_to_day = prevent_night_to_day
        self.max_shifts_per_day = max_shifts_per_day

        self.max_consecutive_work_days = _validate_number_mapping(
            max_consecutive_work_days,
            "Maximální počet pracovních dní za sebou"
        )

        self.max_consecutive_night_shifts = _validate_number_mapping(
            max_consecutive_night_shifts,
            "Maximální počet nočních směn za sebou"
        )

    def _doctor_rest_is_valid(self, assignments, doctor_id):
        shifts_by_date = {}

        for assignment in assignments:
            for doctor in assignment.doctors:
                if doctor.id == doctor_id:
                    shifts_by_date.setdefault(
                        assignment.shift.date,
                        []
                    ).append(assignment.shift.shift_type)

        for shift_types in shifts_by_date.values():
            if len(shift_types) > self.max_shifts_per_day:
                return False

        if self.prevent_night_to_day:
            for current_date, shift_types in shifts_by_date.items():
                if ShiftType.DAY not in shift_types:
                    continue

                previous_date = (
                    date.fromisoformat(current_date) - timedelta(days=1)
                ).isoformat()

                previous_shifts = shifts_by_date.get(previous_date, [])

                if ShiftType.NIGHT in previous_shifts:
                    return False

        max_work_days = self.max_consecutive_work_days.get(doctor_id)

        if max_work_days is not None:
            sorted_dates = sorted(
                date.fromisoformat(current_date)
                for current_date in shifts_by_date
            )

            consecutive_days = 0
            previous_date = None

            for current_date in sorted_dates:
                if (
                    previous_date is not None
                    and current_date == previous_date + timedelta(days=1)
                ):
                    consecutive_days += 1
                else:
                    consecutive_days = 1

                if consecutive_days > max_work_days:
                    return False

                previous_date = current_date

        max_nights = self.max_consecutive_night_shifts.get(doctor_id)

        if max_nights is not None:
            night_dates = []

            for current_date, shift_types in shifts_by_date.items():
                if ShiftType.NIGHT in shift_types:
                    night_dates.append(date.fromisoformat(current_date))

            night_dates.sort()

            consecutive_nights = 0
            previous_date = None

            for current_date in night_dates:
                if (
                    previous_date is not None
                    and current_date == previous_date + timedelta(days=1)
                ):
                    consecutive_nights += 1
                else:
                    consecutive_nights = 1

                if consecutive_nights > max_nights:
                    return False

                previous_date = current_date

        return True

    def is_valid(self, schedule, assignment, hospital):
        """
        Vstup:
            schedule – dosavadní rozpis
            assignment – nové přiřazení
            hospital – nemocnice

        Výstup:
            True, pokud nové přiřazení neporušuje pravidla odpočinku.
        """

        _validate_context(schedule, assignment, hospital)

        assignments = _get_all_assignments(schedule, assignment)

        _validate_known_doctors(
            hospital,
            set(self.max_consecutive_work_days)
            | set(self.max_consecutive_night_shifts)
        )

        for doctor in hospital.doctors:
            if not self._doctor_rest_is_valid(
                assignments,
                doctor.id
            ):
                return False

        return True

    def is_complete(self, schedule, hospital):
        """
        Vstup:
            schedule – hotový rozpis
            hospital – nemocnice

        Výstup:
            True, pokud celý rozpis splňuje pravidla odpočinku.
        """

        _validate_schedule(schedule, hospital)

        if not schedule.is_complete(hospital):
            return False

        for assignment in schedule.assignments:
            _validate_context(schedule, assignment, hospital)

        _validate_known_doctors(
            hospital,
            set(self.max_consecutive_work_days)
            | set(self.max_consecutive_night_shifts)
        )

        for doctor in hospital.doctors:
            if not self._doctor_rest_is_valid(
                schedule.assignments,
                doctor.id
            ):
                return False

        return True


class RelationshipConstraint:
    """
    Kontroluje povolené a zakázané kombinace lékařů na směně.
    """

    def __init__(
        self,
        required_partners=None,
        forbidden_pairs=None,
        weekend_only_pairs=None
    ):
        """
        Vstup:
            required_partners – slovník ID lékaře a množiny jeho povolených
                                partnerů
            forbidden_pairs – dvojice lékařů, kteří nesmějí sloužit společně
            weekend_only_pairs – dvojice, které mohou sloužit společně
                                 pouze o víkendu

        Výstup:
            Vytvoří pravidlo kontroly vztahů mezi lékaři.
        """

        if required_partners is None:
            required_partners = {}

        if not isinstance(required_partners, dict):
            raise TypeError("required_partners musí být slovník.")

        self.required_partners = {}

        for doctor_id, partners in required_partners.items():
            _validate_positive_integer(doctor_id, "ID lékaře")

            if not isinstance(partners, set):
                raise TypeError("Partneři musí být zadáni jako množina ID.")

            if not partners:
                raise ValueError("Množina partnerů nesmí být prázdná.")

            for partner_id in partners:
                _validate_positive_integer(partner_id, "ID partnera")

                if partner_id == doctor_id:
                    raise ValueError("Lékař nemůže být svým vlastním partnerem.")

            self.required_partners[doctor_id] = partners.copy()

        self.forbidden_pairs = _normalize_pairs(
            forbidden_pairs,
            "Zakázané dvojice"
        )

        self.weekend_only_pairs = _normalize_pairs(
            weekend_only_pairs,
            "Víkendové dvojice"
        )

    def _assignment_is_valid(self, assignment):
        assigned_ids = {
            doctor.id for doctor in assignment.doctors
        }

        for doctor_id, partners in self.required_partners.items():
            if doctor_id in assigned_ids:
                if not assigned_ids.intersection(partners):
                    return False

        for first_id, second_id in self.forbidden_pairs:
            if first_id in assigned_ids and second_id in assigned_ids:
                return False

        shift_date = date.fromisoformat(assignment.shift.date)

        for first_id, second_id in self.weekend_only_pairs:
            if (
                first_id in assigned_ids
                and second_id in assigned_ids
                and shift_date.weekday() < 5
            ):
                return False

        return True

    def is_valid(self, schedule, assignment, hospital):
        """
        Vstup:
            schedule – dosavadní rozpis
            assignment – nové přiřazení
            hospital – nemocnice

        Výstup:
            True, pokud kombinace lékařů neporušuje vztahová pravidla.
        """

        _validate_context(schedule, assignment, hospital)

        configured_ids = set(self.required_partners)

        for partners in self.required_partners.values():
            configured_ids.update(partners)

        for pair in self.forbidden_pairs | self.weekend_only_pairs:
            configured_ids.update(pair)

        _validate_known_doctors(hospital, configured_ids)

        return self._assignment_is_valid(assignment)

    def is_complete(self, schedule, hospital):
        """
        Vstup:
            schedule – hotový rozpis
            hospital – nemocnice

        Výstup:
            True, pokud všechny směny splňují vztahová pravidla.
        """

        _validate_schedule(schedule, hospital)

        if not schedule.is_complete(hospital):
            return False

        configured_ids = set(self.required_partners)

        for partners in self.required_partners.values():
            configured_ids.update(partners)

        for pair in self.forbidden_pairs | self.weekend_only_pairs:
            configured_ids.update(pair)

        _validate_known_doctors(hospital, configured_ids)

        for assignment in schedule.assignments:
            _validate_context(schedule, assignment, hospital)

            if not self._assignment_is_valid(assignment):
                return False

        return True

