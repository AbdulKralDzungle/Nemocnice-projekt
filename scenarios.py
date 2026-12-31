
from datetime import date, timedelta

from constraints import (
    AvailabilityConstraint,
    QualificationConstraint,
    RelationshipConstraint,
    RestConstraint,
    WorkloadConstraint
)
from models import Doctor, Hospital, Shift, ShiftType


def _get_shift_types(names):
    """
    Vstup:
        names – seznam názvů typů směn

    Výstup:
        Vrátí množinu odpovídajících hodnot ShiftType.
    """
    try:
        return {ShiftType[name] for name in names}
    except (KeyError, TypeError):
        raise ValueError("Konfigurace obsahuje neznámý typ směny.")


def _get_unavailable_days(doctor_data, dates):
    """
    Vstup:
        doctor_data – konfigurace jednoho lékaře
        dates – data plánovacího období

    Výstup:
        Vrátí množinu nedostupných dat ve formátu YYYY-MM-DD.
    """
    unavailable = set()

    for offset in doctor_data.get("unavailable_day_offsets", []):
        if type(offset) is not int or not 0 <= offset < len(dates):
            raise ValueError("Nedostupný den obsahuje neplatný offset.")

        unavailable.add(dates[offset])

    unavailable_weekdays = set(
        doctor_data.get("unavailable_weekdays", [])
    )
    available_last_weekdays = set(
        doctor_data.get("available_last_weekdays", [])
    )

    for weekday in unavailable_weekdays | available_last_weekdays:
        if type(weekday) is not int or not 0 <= weekday <= 6:
            raise ValueError("Den v týdnu musí být číslo od 0 do 6.")

    for current_date in dates:
        weekday = current_date.weekday()

        if weekday not in unavailable_weekdays:
            continue

        is_last_weekday = (
            current_date + timedelta(days=7)
        ).month != current_date.month

        if weekday not in available_last_weekdays or not is_last_weekday:
            unavailable.add(current_date)

    for period in doctor_data.get("unavailable_periods", []):
        start = period["start_day_offset"]
        end = period["end_day_offset"]

        if (
            type(start) is not int
            or type(end) is not int
            or start < 0
            or end < start
            or end >= len(dates)
        ):
            raise ValueError("Období nedostupnosti obsahuje neplatné offsety.")

        unavailable.update(dates[start:end + 1])

    return {current_date.isoformat() for current_date in unavailable}


def _create_doctors(doctor_data_list, dates):
    """
    Vstup:
        doctor_data_list – konfigurace lékařů načtená z JSON
        dates – data plánovacího období

    Výstup:
        Vrátí seznam objektů Doctor.
    """
    doctors = []

    for data in doctor_data_list:
        allowed_types = data.get("allowed_shift_types")
        doctor_id = data["id"]
        doctor_name = data.get("name")

        if not isinstance(doctor_name, str) or not doctor_name.strip():
            doctor_name = f"Lékař {doctor_id}"

        doctors.append(
            Doctor(
                id=doctor_id,
                name=doctor_name,
                qualifications=set(data.get("qualifications", [])),
                unavailable_days=_get_unavailable_days(data, dates),
                max_shifts=data.get("max_shifts"),
                min_shifts=data.get("min_shifts", 0),
                allowed_shift_types=(
                    _get_shift_types(allowed_types)
                    if allowed_types is not None
                    else None
                ),
                preferred_shifts=_get_shift_types(
                    data.get("preferred_shifts", [])
                )
            )
        )

    if not doctors:
        raise ValueError("Scénář musí obsahovat alespoň jednoho lékaře.")

    return doctors


def _create_shifts(patterns, dates):
    """
    Vstup:
        patterns – pravidla směn načtená z JSON
        dates – data plánovacího období

    Výstup:
        Vrátí seznam objektů Shift.
    """
    shifts = []

    for current_date in dates:
        for pattern in patterns:
            if current_date.weekday() not in pattern.get("weekdays", range(7)):
                continue

            try:
                shift_type = ShiftType[pattern["shift_type"]]
            except (KeyError, TypeError):
                raise ValueError("Konfigurace obsahuje neznámý typ směny.")

            shifts.append(
                Shift(
                    date=current_date.isoformat(),
                    shift_type=shift_type,
                    required_doctors=pattern["required_doctors"],
                    required_qualifications=set(
                        pattern.get("required_qualifications", [])
                    )
                )
            )

    if not shifts:
        raise ValueError("Konfigurace nevytvořila žádné směny.")

    return shifts


def _create_date_shift_restrictions(doctor_data_list, dates):
    """
    Vstup:
        doctor_data_list – konfigurace lékařů
        dates – data plánovacího období

    Výstup:
        Vrátí omezení směn podle ID lékaře a konkrétního data.
    """
    restrictions = {}

    for doctor_data in doctor_data_list:
        doctor_id = doctor_data["id"]

        for period in doctor_data.get("shift_type_restrictions", []):
            allowed_types = _get_shift_types(period["allowed_shift_types"])
            start = period["start_day_offset"]
            end = period["end_day_offset"]

            if (
                type(start) is not int
                or type(end) is not int
                or start < 0
                or end < start
                or end >= len(dates)
            ):
                raise ValueError("Omezení směn obsahuje neplatné offsety.")

            for current_date in dates[start:end + 1]:
                key = (doctor_id, current_date.isoformat())

                if key in restrictions:
                    raise ValueError(
                        "Konfigurace obsahuje překrývající se omezení směn."
                    )

                restrictions[key] = allowed_types

    return restrictions


def _get_number_mapping(values):
    """
    Vstup:
        values – slovník s ID lékařů jako textovými klíči

    Výstup:
        Vrátí slovník s celočíselnými ID lékařů.
    """
    return {
        int(doctor_id): number
        for doctor_id, number in values.items()
    }


def _create_constraints(data, doctors_data, dates, shifts):
    """
    Vstup:
        data – konfigurace omezení
        doctors_data – konfigurace lékařů
        dates – data plánovacího období
        shifts – vytvořené směny

    Výstup:
        Vrátí seznam objektů omezení pro solver.
    """
    constraints = [
        AvailabilityConstraint(
            _create_date_shift_restrictions(doctors_data, dates)
        ),
        WorkloadConstraint(
            _get_number_mapping(data["workload"]["weekly_min_day_shifts"])
        ),
        RestConstraint(
            prevent_night_to_day=data["rest"]["prevent_night_to_day"],
            max_consecutive_work_days=_get_number_mapping(
                data["rest"]["max_consecutive_work_days"]
            ),
            max_consecutive_night_shifts=_get_number_mapping(
                data["rest"]["max_consecutive_night_shifts"]
            ),
            max_shifts_per_day=data["rest"]["max_shifts_per_day"]
        )
    ]

    if any(shift.required_qualifications for shift in shifts):
        constraints.append(QualificationConstraint())

    relationships = data["relationships"]

    required_partners = {
        int(doctor_id): set(partner_ids)
        for doctor_id, partner_ids in relationships["required_partners"].items()
    }

    if (
        required_partners
        or relationships["forbidden_pairs"]
        or relationships["weekend_only_pairs"]
    ):
        constraints.append(
            RelationshipConstraint(
                required_partners=required_partners,
                forbidden_pairs=relationships["forbidden_pairs"],
                weekend_only_pairs=relationships["weekend_only_pairs"]
            )
        )

    return constraints


def _merge_scenario_doctors(hospital, scenario_doctors, dates):
    """
    Vstup:
        hospital – nemocnice obsahující základní údaje lékařů
        scenario_doctors – seznam lékařů a jejich scénářových omezení
        dates – data plánovacího období

    Výstup:
        Vrátí vybrané lékaře s údaji nemocnice a omezeními scénáře.
    """
    hospital_doctors = {
        doctor.id: doctor
        for doctor in hospital.doctors
    }
    doctors = []
    used_ids = set()

    for scenario_data in scenario_doctors:
        doctor_id = scenario_data["id"]

        if doctor_id in used_ids:
            raise ValueError("Scénář obsahuje duplicitní ID lékaře.")

        if doctor_id not in hospital_doctors:
            raise ValueError(
                f"Lékař s ID {doctor_id} není ve vybrané nemocnici."
            )

        used_ids.add(doctor_id)
        base = hospital_doctors[doctor_id]

        unavailable_days = set(base.unavailable_days)
        unavailable_days.update(
            _get_unavailable_days(scenario_data, dates)
        )

        allowed_types = scenario_data.get("allowed_shift_types")
        preferred_types = scenario_data.get("preferred_shifts")

        doctors.append(
            Doctor(
                id=base.id,
                name=base.name,
                qualifications=set(base.qualifications),
                unavailable_days=unavailable_days,
                max_shifts=scenario_data.get("max_shifts", base.max_shifts),
                min_shifts=scenario_data.get("min_shifts", base.min_shifts),
                allowed_shift_types=(
                    _get_shift_types(allowed_types)
                    if allowed_types is not None
                    else set(base.allowed_shift_types)
                ),
                preferred_shifts=(
                    _get_shift_types(preferred_types)
                    if preferred_types is not None
                    else set(base.preferred_shifts)
                )
            )
        )

    if not doctors:
        raise ValueError("Scénář musí obsahovat alespoň jednoho lékaře.")

    return doctors


def create_scenario(
    scenario_code,
    scenarios_data,
    planning_start_date,
    hospital=None
):
    """
    Vstup:
        scenario_code – označení vybraného scénáře
        scenarios_data – slovník načtený z data/scenarios.json
        planning_start_date – datum začátku plánování ve formátu YYYY-MM-DD
        hospital – základní nemocnice, ze které se převezmou údaje lékařů

    Výstup:
        Vrátí nemocnici s pravidly scénáře a seznam omezení.
    """
    if not isinstance(scenario_code, str):
        raise TypeError("Označení scénáře musí být text.")

    if hospital is not None and not isinstance(hospital, Hospital):
        raise TypeError("hospital musí být objekt Hospital.")

    if not isinstance(scenarios_data, dict):
        raise TypeError("Data scénářů musí být slovník.")

    try:
        scenario_data = scenarios_data[scenario_code.strip().upper()]
    except KeyError:
        raise ValueError(f"Scénář {scenario_code} není v konfiguraci.")

    if not isinstance(scenario_data, dict):
        raise TypeError("Definice scénáře musí být slovník.")

    try:
        start_date = date.fromisoformat(planning_start_date)
    except (TypeError, ValueError):
        raise ValueError("Počáteční datum musí mít formát YYYY-MM-DD.")

    if start_date.isoformat() != planning_start_date:
        raise ValueError("Počáteční datum musí mít formát YYYY-MM-DD.")

    planning_days = scenario_data["planning_days"]

    if type(planning_days) is not int or planning_days < 1:
        raise ValueError("planning_days musí být kladné celé číslo.")

    dates = [
        start_date + timedelta(days=offset)
        for offset in range(planning_days)
    ]

    required_weekday = scenario_data["start_weekday"]

    if type(required_weekday) is not int or not 0 <= required_weekday <= 6:
        raise ValueError("start_weekday musí být číslo od 0 do 6.")

    if start_date.weekday() != required_weekday:
        raise ValueError(
            "Počáteční datum neodpovídá požadovanému dni v týdnu scénáře."
        )

    doctors_data = scenario_data["doctors"]

    if hospital is None:
        doctors = _create_doctors(doctors_data, dates)
        hospital_name = scenario_data["name"]
    else:
        doctors = _merge_scenario_doctors(hospital, doctors_data, dates)
        hospital_name = hospital.name

    shifts = _create_shifts(scenario_data["shift_patterns"], dates)

    planning_hospital = Hospital(
        name=hospital_name,
        doctors=doctors,
        shifts=shifts,
        planning_days=planning_days
    )

    constraints = _create_constraints(
        scenario_data["constraints"],
        doctors_data,
        dates,
        shifts
    )

    return planning_hospital, constraints

