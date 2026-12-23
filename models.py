
from enum import Enum, auto
from datetime import date


class ShiftType(Enum):
    """Typ pracovní směny."""

    DAY = auto()
    NIGHT = auto()


class SearchMode(Enum):
    """Režim vyhledávání rozpisů."""

    UNLIMITED = auto()
    LIMIT = auto()
    TIMEOUT = auto()


class RunStatus(Enum):
    """Aktuální stav výpočtu."""

    IDLE = auto()
    RUNNING = auto()
    PAUSED = auto()
    COMPLETED = auto()
    STOPPED = auto()
    FAILED = auto()


def _validate_date(value, field_name):
    """
    Vstup:
        value – datum ve formátu YYYY-MM-DD
        field_name – název kontrolovaného údaje

    Výstup:
        Vrátí platné datum, jinak vyvolá výjimku.
    """

    if not isinstance(value, str):
        raise TypeError(f"{field_name} musí být text.")

    try:
        parsed_date = date.fromisoformat(value)
    except ValueError:
        raise ValueError(f"{field_name} musí být platné datum YYYY-MM-DD.")

    if parsed_date.isoformat() != value:
        raise ValueError(f"{field_name} musí být ve formátu YYYY-MM-DD.")

    return value


def _validate_shift_types(values, default_values, field_name):
    """
    Vstup:
        values – množina typů směn
        default_values – výchozí množina při neuvedení hodnoty
        field_name – název kontrolovaného údaje

    Výstup:
        Vrátí samostatnou množinu platných typů směn.
    """

    if values is None:
        return default_values.copy()

    if not isinstance(values, set):
        raise TypeError(f"{field_name} musí být množina.")

    for value in values:
        if not isinstance(value, ShiftType):
            raise TypeError(f"{field_name} obsahuje neplatný typ směny.")

    return values.copy()


def _shift_key(shift):
    """
    Vstup:
        shift – objekt směny

    Výstup:
        Vrátí jednoznačnou kombinaci data a typu směny.
    """

    return shift.date, shift.shift_type


class Doctor:
    """Uchovává informace o jednom lékaři."""

    def __init__(
        self,
        doctor_id: int,
        name: str,
        qualifications=None,
        unavailable_days=None,
        max_shifts=None,
        min_shifts=0,
        allowed_shift_types=None,
        preferred_shifts=None
    ):
        """
        Vstup:
            doctor_id – jedinečné kladné ID lékaře
            name – jméno lékaře
            qualifications – množina kvalifikací
            unavailable_days – množina nedostupných dat
            max_shifts – maximální počet služeb nebo None
            min_shifts – minimální počet služeb
            allowed_shift_types – povolené typy směn
            preferred_shifts – preferované typy směn

        Výstup:
            Vytvoří objekt lékaře.
        """

        if type(doctor_id) is not int or doctor_id < 1:
            raise ValueError("ID lékaře musí být kladné celé číslo.")

        if not isinstance(name, str) or not name.strip():
            raise ValueError("Jméno lékaře nesmí být prázdné.")

        if qualifications is None:
            qualifications = set()

        if not isinstance(qualifications, set):
            raise TypeError("Kvalifikace musí být množina.")

        for qualification in qualifications:
            if not isinstance(qualification, str) or not qualification.strip():
                raise ValueError("Kvalifikace musí být neprázdný text.")

        if unavailable_days is None:
            unavailable_days = set()

        if not isinstance(unavailable_days, set):
            raise TypeError("Nedostupné dny musí být množina.")

        for unavailable_day in unavailable_days:
            _validate_date(unavailable_day, "Nedostupný den")

        if type(min_shifts) is not int or min_shifts < 0:
            raise ValueError("Minimální počet služeb musí být nezáporné číslo.")

        if max_shifts is not None:
            if type(max_shifts) is not int or max_shifts < 0:
                raise ValueError("Maximální počet služeb musí být nezáporné číslo.")

            if min_shifts > max_shifts:
                raise ValueError("Minimum služeb nesmí být větší než maximum.")

        allowed_shift_types = _validate_shift_types(
            allowed_shift_types,
            set(ShiftType),
            "Povolené směny"
        )

        preferred_shifts = _validate_shift_types(
            preferred_shifts,
            set(),
            "Preferované směny"
        )

        if not preferred_shifts.issubset(allowed_shift_types):
            raise ValueError("Preferovaná směna musí být zároveň povolená.")

        self.id = doctor_id
        self.name = name.strip()
        self.qualifications = qualifications.copy()
        self.unavailable_days = unavailable_days.copy()
        self.max_shifts = max_shifts
        self.min_shifts = min_shifts
        self.allowed_shift_types = allowed_shift_types
        self.preferred_shifts = preferred_shifts


class Shift:
    """Uchovává informace o jedné plánované směně."""

    def __init__(
        self,
        date: str,
        shift_type: ShiftType,
        required_doctors: int,
        required_qualifications=None
    ):
        """
        Vstup:
            date – datum směny ve formátu YYYY-MM-DD
            shift_type – denní nebo noční směna
            required_doctors – požadovaný počet lékařů
            required_qualifications – požadované kvalifikace

        Výstup:
            Vytvoří objekt směny.
        """

        _validate_date(date, "Datum směny")

        if not isinstance(shift_type, ShiftType):
            raise TypeError("Neplatný typ směny.")

        if type(required_doctors) is not int or required_doctors < 1:
            raise ValueError("Počet lékařů musí být kladné celé číslo.")

        if required_qualifications is None:
            required_qualifications = set()

        if not isinstance(required_qualifications, set):
            raise TypeError("Požadované kvalifikace musí být množina.")

        for qualification in required_qualifications:
            if not isinstance(qualification, str) or not qualification.strip():
                raise ValueError("Kvalifikace musí být neprázdný text.")

        self.date = date
        self.shift_type = shift_type
        self.required_doctors = required_doctors
        self.required_qualifications = required_qualifications.copy()


class Assignment:
    """Spojuje jednu směnu s přiřazenými lékaři."""

    def __init__(self, shift: Shift, doctors=None):
        """
        Vstup:
            shift – směna, ke které se přiřazují lékaři
            doctors – seznam přiřazených lékařů

        Výstup:
            Vytvoří přiřazení lékařů ke směně.
        """

        if not isinstance(shift, Shift):
            raise TypeError("Musí být zadána platná směna.")

        if doctors is None:
            doctors = []

        if not isinstance(doctors, list):
            raise TypeError("Lékaři musí být zadáni jako seznam.")

        doctor_ids = set()

        for doctor in doctors:
            if not isinstance(doctor, Doctor):
                raise TypeError("Seznam obsahuje neplatného lékaře.")

            if doctor.id in doctor_ids:
                raise ValueError("Jeden lékař nemůže být přiřazen dvakrát.")

            doctor_ids.add(doctor.id)

        if len(doctors) > shift.required_doctors:
            raise ValueError("Na směně je příliš mnoho lékařů.")

        self.shift = shift
        self.doctors = doctors.copy()


class Schedule:
    """Uchovává přiřazení lékařů ke všem plánovaným směnám."""

    def __init__(self, assignments=None):
        """
        Vstup:
            assignments – seznam existujících přiřazení

        Výstup:
            Vytvoří rozpis a ověří všechna jeho přiřazení.
        """

        if assignments is None:
            assignments = []

        if not isinstance(assignments, list):
            raise TypeError("Přiřazení musí být zadána jako seznam.")

        self.assignments = []

        for assignment in assignments:
            self.add_assignment(assignment)

    def add_assignment(self, assignment):
        """
        Vstup:
            assignment – nové přiřazení směny

        Výstup:
            Přidá přiřazení do rozpisu.
            Odmítne neplatný nebo již existující termín směny.
        """

        if not isinstance(assignment, Assignment):
            raise TypeError("Musí být zadáno platné přiřazení.")

        for existing in self.assignments:
            if _shift_key(existing.shift) == _shift_key(assignment.shift):
                raise ValueError("Tato směna již v rozpisu existuje.")

        self.assignments.append(assignment)

    def is_complete(self, hospital):
        """
        Vstup:
            hospital – nemocnice obsahující všechny plánované směny

        Výstup:
            True, pokud jsou všechny směny obsazeny požadovaným
            počtem lékařů. Jinak vrátí False.
        """

        if not isinstance(hospital, Hospital):
            raise TypeError("Musí být zadána platná nemocnice.")

        if len(self.assignments) != len(hospital.shifts):
            return False

        for shift in hospital.shifts:
            found = False

            for assignment in self.assignments:
                if _shift_key(assignment.shift) == _shift_key(shift):
                    if assignment.shift.required_doctors != shift.required_doctors:
                        return False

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
            Vrátí seznam všech přiřazení obsahujících daného lékaře.
        """

        if not isinstance(doctor, Doctor):
            raise TypeError("Musí být zadán platný lékař.")

        result = []

        for assignment in self.assignments:
            for assigned_doctor in assignment.doctors:
                if assigned_doctor.id == doctor.id:
                    result.append(assignment)
                    break

        return result


class Hospital:
    """Uchovává lékaře a směny jedné nemocnice nebo oddělení."""

    def __init__(self, name: str, doctors: list, shifts: list, planning_days: int):
        """
        Vstup:
            name – název nemocnice nebo oddělení
            doctors – seznam lékařů
            shifts – seznam plánovaných směn
            planning_days – počet plánovaných dnů

        Výstup:
            Vytvoří objekt nemocnice s ověřenými vstupními údaji.
        """

        if not isinstance(name, str) or not name.strip():
            raise ValueError("Název nemocnice nesmí být prázdný.")

        if not isinstance(doctors, list) or not isinstance(shifts, list):
            raise TypeError("Lékaři a směny musí být zadáni jako seznamy.")

        if type(planning_days) is not int or planning_days < 1:
            raise ValueError("Počet plánovaných dnů musí být kladné celé číslo.")

        doctor_ids = set()

        for doctor in doctors:
            if not isinstance(doctor, Doctor):
                raise TypeError("Seznam obsahuje neplatného lékaře.")

            if doctor.id in doctor_ids:
                raise ValueError("ID lékařů musí být jedinečná.")

            doctor_ids.add(doctor.id)

        shift_keys = set()
        dates = set()

        for shift in shifts:
            if not isinstance(shift, Shift):
                raise TypeError("Seznam obsahuje neplatnou směnu.")

            key = _shift_key(shift)

            if key in shift_keys:
                raise ValueError("Stejná směna je zadána vícekrát.")

            shift_keys.add(key)
            dates.add(shift.date)

        if len(dates) != planning_days:
            raise ValueError("Počet různých dat neodpovídá plánovacímu období.")

        for current_date in dates:
            for shift_type in ShiftType:
                if (current_date, shift_type) not in shift_keys:
                    raise ValueError("Každý plánovaný den musí obsahovat denní i noční směnu.")

        self.name = name.strip()
        self.doctors = doctors.copy()
        self.shifts = shifts.copy()
        self.planning_days = planning_days


class SearchConfig:
    """Uchovává nastavení vyhledávání platných rozpisů."""

    def __init__(
        self,
        mode: SearchMode,
        worker_count: int,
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
            Vytvoří a ověří konfiguraci výpočtu.
        """

        if not isinstance(mode, SearchMode):
            raise TypeError("Neplatný režim vyhledávání.")

        if type(worker_count) is not int or worker_count < 1:
            raise ValueError("Počet pracovníků musí být kladné celé číslo.")

        if solution_limit is not None:
            if type(solution_limit) is not int or solution_limit < 1:
                raise ValueError("Limit řešení musí být kladné celé číslo.")

        if timeout_seconds is not None:
            if (
                isinstance(timeout_seconds, bool)
                or not isinstance(timeout_seconds, (int, float))
                or not timeout_seconds > 0
            ):
                raise ValueError("Časový limit musí být kladné číslo.")

        if mode == SearchMode.UNLIMITED:
            if solution_limit is not None or timeout_seconds is not None:
                raise ValueError("UNLIMITED nepoužívá limit ani časový limit.")

        elif mode == SearchMode.LIMIT:
            if solution_limit is None or timeout_seconds is not None:
                raise ValueError("LIMIT vyžaduje pouze počet řešení.")

        elif mode == SearchMode.TIMEOUT:
            if timeout_seconds is None or solution_limit is not None:
                raise ValueError("TIMEOUT vyžaduje pouze časový limit.")

        self.mode = mode
        self.worker_count = worker_count
        self.solution_limit = solution_limit
        self.timeout_seconds = timeout_seconds

