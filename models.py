
from datetime import date
from enum import Enum, auto


class ShiftType(Enum):
    DAY = auto()
    NIGHT = auto()


class SearchMode(Enum):
    UNLIMITED = auto()
    LIMIT = auto()
    TIMEOUT = auto()


class RunStatus(Enum):
    IDLE = auto()
    RUNNING = auto()
    PAUSED = auto()
    COMPLETED = auto()
    STOPPED = auto()
    FAILED = auto()


def _validate_id(value):
    if type(value) is not int or value < 1:
        raise ValueError("ID musí být kladné celé číslo.")


def _validate_name(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Jméno musí být neprázdný text.")


def _validate_date(value):
    if not isinstance(value, str):
        raise TypeError("Datum musí být text.")

    try:
        parsed_date = date.fromisoformat(value)
    except ValueError:
        raise ValueError("Datum musí být ve formátu YYYY-MM-DD.")

    if parsed_date.isoformat() != value:
        raise ValueError("Datum musí být ve formátu YYYY-MM-DD.")


def _validate_string_set(value, field_name):
    if not isinstance(value, set):
        raise TypeError(f"{field_name} musí být množina.")

    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise ValueError(f"{field_name} musí obsahovat neprázdné texty.")


def _validate_positive_number(value, field_name, allow_none=False):
    if allow_none and value is None:
        return

    if type(value) is not int or value < 1:
        raise ValueError(f"{field_name} musí být kladné celé číslo.")


class Doctor:

    def __init__(
        self,
        id,
        name,
        qualifications=None,
        unavailable_days=None,
        max_shifts=None,
        min_shifts=0,
        allowed_shift_types=None,
        preferred_shifts=None
    ):
        """
        Vstup:
            id – jednoznačné ID lékaře
            name – jméno lékaře
            qualifications – množina kvalifikací
            unavailable_days – množina nedostupných dat
            max_shifts – maximální počet služeb
            min_shifts – minimální počet služeb
            allowed_shift_types – povolené typy směn
            preferred_shifts – preferované typy směn

        Výstup:
            Vytvoří lékaře s ověřenými údaji.
        """

        self.id = id
        self.name = name
        self.qualifications = qualifications if qualifications is not None else set()
        self.unavailable_days = unavailable_days if unavailable_days is not None else set()
        self.max_shifts = max_shifts
        self.min_shifts = min_shifts
        self.allowed_shift_types = (
            allowed_shift_types
            if allowed_shift_types is not None
            else {ShiftType.DAY, ShiftType.NIGHT}
        )
        self.preferred_shifts = preferred_shifts if preferred_shifts is not None else set()

    @property
    def id(self):
        return self._id

    @id.setter
    def id(self, value):
        _validate_id(value)
        self._id = value

    @property
    def name(self):
        return self._name

    @name.setter
    def name(self, value):
        _validate_name(value)
        self._name = value

    @property
    def qualifications(self):
        return self._qualifications

    @qualifications.setter
    def qualifications(self, value):
        _validate_string_set(value, "Kvalifikace")
        self._qualifications = value.copy()

    @property
    def unavailable_days(self):
        return self._unavailable_days

    @unavailable_days.setter
    def unavailable_days(self, value):
        if not isinstance(value, set):
            raise TypeError("Nedostupné dny musí být množina.")

        for current_date in value:
            _validate_date(current_date)

        self._unavailable_days = value.copy()

    @property
    def max_shifts(self):
        return self._max_shifts

    @max_shifts.setter
    def max_shifts(self, value):
        _validate_positive_number(value, "Maximální počet služeb", True)
        self._max_shifts = value

    @property
    def min_shifts(self):
        return self._min_shifts

    @min_shifts.setter
    def min_shifts(self, value):
        if type(value) is not int or value < 0:
            raise ValueError("Minimální počet služeb nesmí být záporný.")
        self._min_shifts = value

    @property
    def allowed_shift_types(self):
        return self._allowed_shift_types

    @allowed_shift_types.setter
    def allowed_shift_types(self, value):
        if not isinstance(value, set):
            raise TypeError("Povolené směny musí být množina.")

        if not all(isinstance(item, ShiftType) for item in value):
            raise TypeError("Povolené směny musí obsahovat typ ShiftType.")

        self._allowed_shift_types = value.copy()

    @property
    def preferred_shifts(self):
        return self._preferred_shifts

    @preferred_shifts.setter
    def preferred_shifts(self, value):
        if not isinstance(value, set):
            raise TypeError("Preferované směny musí být množina.")

        if not all(isinstance(item, ShiftType) for item in value):
            raise TypeError("Preferované směny musí obsahovat typ ShiftType.")

        self._preferred_shifts = value.copy()


class Shift:

    def __init__(
        self,
        date,
        shift_type,
        required_doctors,
        required_qualifications=None
    ):
        """
        Vstup:
            date – datum směny ve formátu YYYY-MM-DD
            shift_type – denní nebo noční směna
            required_doctors – požadovaný počet lékařů
            required_qualifications – požadované kvalifikace

        Výstup:
            Vytvoří směnu s ověřenými údaji.
        """

        self.date = date
        self.shift_type = shift_type
        self.required_doctors = required_doctors
        self.required_qualifications = (
            required_qualifications
            if required_qualifications is not None
            else set()
        )

    @property
    def date(self):
        return self._date

    @date.setter
    def date(self, value):
        _validate_date(value)
        self._date = value

    @property
    def shift_type(self):
        return self._shift_type

    @shift_type.setter
    def shift_type(self, value):
        if not isinstance(value, ShiftType):
            raise TypeError("Typ směny musí být ShiftType.")
        self._shift_type = value

    @property
    def required_doctors(self):
        return self._required_doctors

    @required_doctors.setter
    def required_doctors(self, value):
        _validate_positive_number(value, "Počet lékařů")
        self._required_doctors = value

    @property
    def required_qualifications(self):
        return self._required_qualifications

    @required_qualifications.setter
    def required_qualifications(self, value):
        _validate_string_set(value, "Požadované kvalifikace")
        self._required_qualifications = value.copy()


class Assignment:

    def __init__(self, shift, doctors=None):
        """
        Vstup:
            shift – směna, která má být obsazena
            doctors – seznam přiřazených lékařů

        Výstup:
            Vytvoří přiřazení lékařů ke směně.
        """

        self.shift = shift
        self.doctors = doctors if doctors is not None else []

    @property
    def shift(self):
        return self._shift

    @shift.setter
    def shift(self, value):
        if not isinstance(value, Shift):
            raise TypeError("Přiřazení musí obsahovat platnou směnu.")
        self._shift = value

    @property
    def doctors(self):
        return self._doctors

    @doctors.setter
    def doctors(self, value):
        if not isinstance(value, list):
            raise TypeError("Lékaři musí být zadáni jako seznam.")

        doctor_ids = set()

        for doctor in value:
            if not isinstance(doctor, Doctor):
                raise TypeError("Seznam může obsahovat pouze lékaře.")

            if doctor.id in doctor_ids:
                raise ValueError("Lékař nesmí být přiřazen ke směně dvakrát.")

            doctor_ids.add(doctor.id)

        if len(value) > self.shift.required_doctors:
            raise ValueError("Na směně je příliš mnoho lékařů.")

        self._doctors = value.copy()


class Schedule:

    def __init__(self, assignments=None):
        """
        Vstup:
            assignments – seznam existujících přiřazení

        Výstup:
            Vytvoří rozpis a ověří jeho přiřazení.
        """

        self.assignments = assignments if assignments is not None else []

    @property
    def assignments(self):
        return self._assignments

    @assignments.setter
    def assignments(self, value):
        if not isinstance(value, list):
            raise TypeError("Přiřazení musí být zadána jako seznam.")

        self._assignments = []

        for assignment in value:
            self.add_assignment(assignment)

    def add_assignment(self, assignment):
        """
        Vstup:
            assignment – nové přiřazení směny

        Výstup:
            Přidá přiřazení do rozpisu nebo vyvolá výjimku,
            pokud je směna již obsazena.
        """

        if not isinstance(assignment, Assignment):
            raise TypeError("Lze přidat pouze platné přiřazení.")

        for existing in self.assignments:
            if (
                existing.shift.date == assignment.shift.date
                and existing.shift.shift_type == assignment.shift.shift_type
            ):
                raise ValueError("Tato směna již v rozpisu existuje.")

        self._assignments.append(assignment)

    def is_complete(self, hospital):
        """
        Vstup:
            hospital – nemocnice s požadovanými směnami

        Výstup:
            True, pokud jsou všechny směny nemocnice v rozpisu.
        """

        if not isinstance(hospital, Hospital):
            raise TypeError("Musí být zadána platná nemocnice.")

        if len(self.assignments) != len(hospital.shifts):
            return False

        for shift in hospital.shifts:
            found = False

            for assignment in self.assignments:
                if (
                    assignment.shift.date == shift.date
                    and assignment.shift.shift_type == shift.shift_type
                ):
                    if len(assignment.doctors) != shift.required_doctors:
                        return False

                    found = True
                    break

            if not found:
                return False

        return True

    def get_doctor_assignments(self, doctor):
        """
        Vstup:
            doctor – lékař, jehož služby hledáme

        Výstup:
            Seznam všech přiřazení, ve kterých lékař pracuje.
        """

        if not isinstance(doctor, Doctor):
            raise TypeError("Musí být zadán platný lékař.")

        result = []

        for assignment in self.assignments:
            for assigned_doctor in assignment.doctors:
                if assigned_doctor.id == doctor.id:
                    result.append(assignment)

        return result


class Hospital:

    def __init__(self, name, doctors, shifts, planning_days=None):
        """
        Vstup:
            name – název nemocnice nebo oddělení
            doctors – seznam lékařů
            shifts – seznam plánovaných směn
            planning_days – počet plánovaných dní

        Výstup:
            Vytvoří nemocnici s ověřenými lékaři a směnami.
        """

        self.name = name
        self.doctors = doctors
        self.shifts = shifts
        self.planning_days = planning_days

    @property
    def name(self):
        return self._name

    @name.setter
    def name(self, value):
        _validate_name(value)
        self._name = value

    @property
    def doctors(self):
        return self._doctors

    @doctors.setter
    def doctors(self, value):
        if not isinstance(value, list):
            raise TypeError("Lékaři musí být zadáni jako seznam.")

        doctor_ids = set()

        for doctor in value:
            if not isinstance(doctor, Doctor):
                raise TypeError("Nemocnice může obsahovat pouze lékaře.")

            if doctor.id in doctor_ids:
                raise ValueError("ID lékařů musí být jedinečná.")

            doctor_ids.add(doctor.id)

        self._doctors = value.copy()

    @property
    def shifts(self):
        return self._shifts

    @shifts.setter
    def shifts(self, value):
        if not isinstance(value, list):
            raise TypeError("Směny musí být zadány jako seznam.")

        shift_keys = set()

        for shift in value:
            if not isinstance(shift, Shift):
                raise TypeError("Nemocnice může obsahovat pouze směny.")

            key = (shift.date, shift.shift_type)

            if key in shift_keys:
                raise ValueError("Stejná směna nesmí být zadána dvakrát.")

            shift_keys.add(key)

        self._shifts = value.copy()

    @property
    def planning_days(self):
        return self._planning_days

    @planning_days.setter
    def planning_days(self, value):
        _validate_positive_number(value, "Počet plánovaných dní", True)
        self._planning_days = value


class SearchConfig:

    def __init__(
        self,
        mode,
        worker_count,
        solution_limit=None,
        timeout_seconds=None
    ):
        """
        Vstup:
            mode – režim vyhledávání
            worker_count – počet výpočetních pracovníků
            solution_limit – maximální počet řešení
            timeout_seconds – časový limit v sekundách

        Výstup:
            Vytvoří konfiguraci vyhledávání s ověřenými hodnotami.
        """

        self.solution_limit = solution_limit
        self.timeout_seconds = timeout_seconds
        self.worker_count = worker_count
        self.mode = mode

    @property
    def mode(self):
        return self._mode

    @mode.setter
    def mode(self, value):
        if not isinstance(value, SearchMode):
            raise TypeError("Režim musí být SearchMode.")

        if value == SearchMode.LIMIT and self.solution_limit is None:
            raise ValueError("Režim LIMIT vyžaduje počet řešení.")

        if value == SearchMode.TIMEOUT and self.timeout_seconds is None:
            raise ValueError("Režim TIMEOUT vyžaduje časový limit.")

        self._mode = value

    @property
    def worker_count(self):
        return self._worker_count

    @worker_count.setter
    def worker_count(self, value):
        _validate_positive_number(value, "Počet pracovníků")
        self._worker_count = value

    @property
    def solution_limit(self):
        return self._solution_limit

    @solution_limit.setter
    def solution_limit(self, value):
        _validate_positive_number(value, "Limit řešení", True)

        if (
            value is None
            and getattr(self, "_mode", None) == SearchMode.LIMIT
        ):
            raise ValueError("Režim LIMIT vyžaduje počet řešení.")

        self._solution_limit = value

    @property
    def timeout_seconds(self):
        return self._timeout_seconds

    @timeout_seconds.setter
    def timeout_seconds(self, value):
        if value is not None:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise TypeError("Časový limit musí být číslo.")

            if value <= 0:
                raise ValueError("Časový limit musí být kladný.")

        if (
            value is None
            and getattr(self, "_mode", None) == SearchMode.TIMEOUT
        ):
            raise ValueError("Režim TIMEOUT vyžaduje časový limit.")

        self._timeout_seconds = value

