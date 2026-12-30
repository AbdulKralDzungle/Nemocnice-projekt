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
        names – názvy typů směn uvedené v konfiguraci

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
        doctor_data – dočasná omezení jednoho lékaře ve scénáři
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


def _create_doctors(doctor_data_list, hospital_doctors, dates):
    """
    Vstup:
        doctor_data_list – ID aktivních lékařů a jejich dočasná omezení
        hospital_doctors – základní seznam lékařů z nemocnice
        dates – data plánovacího období

    Výstup:
        Vrátí kopie vybraných lékařů s použitými omezeními scénáře.
    """
    hospital_doctors_by_id = {
        doctor.id: doctor for doctor in hospital_doctors
    }
    doctors = []
    selected_ids = set()

    for data in doctor_data_list:
        doctor_id = data["id"]

        if doctor_id in selected_ids:
            raise ValueError("Scénář obsahuje duplicitní ID lékaře.")

        selected_ids.add(doctor_id)

        try:
            original = hospital_doctors_by_id[doctor_id]
        except KeyError:
            raise ValueError(
                f"Lékař s ID {doctor_id} není v souboru hospital.json."
            )

        unavailable_days = set(original.unavailable_days)
        unavailable_days.update(_get_unavailable_days(data, dates))

        allowed_types = set(original.allowed_shift_types)

        if "allowed_shift_types" in data:
            allowed_types.intersection_update(
                _get_shift_types(data["allowed_shift_types"])
            )

        preferred_shifts = set(original.preferred_shifts)

        if "preferred_shifts" in data:
            preferred_shifts = _get_shift_types(data["preferred_shifts"])

        doctors.append(
            Doctor(
                id=original.id,
                name=original.name,
                qualifications=set(original.qualifications),
                unavailable_days=unavailable_days,
                max_shifts=data.get("max_shifts", original.max_shifts),
                min_shifts=data.get("min_shifts", original.min_shifts),
                allowed_shift_types=allowed_types,
                preferred_shifts=preferred_shifts
            )
        )

    if not doctors:
        raise ValueError("Scénář musí obsahovat alespoň jednoho lékaře.")

    return doctors


def _create_shifts(patterns, dates):
    """
    Vstup:
        patterns – vzory směn načtené ze scénáře
        dates – data plánovacího období

    Výstup:
        Vrátí seznam směn vytvořených podle vzorů.
    """
    shifts = []

    for current_date in dates:
        for pattern in patterns:
            if current_date.weekday() not in pattern.get(
                "weekdays",
                range(7)
            ):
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
        doctor_data_list – dočasná omezení typů směn pro lékaře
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
        data – pravidla plánování ze scénáře
        doctors_data – dočasná omezení jednotlivých lékařů
        dates – data plánovacího období
        shifts – vytvořené směny

    Výstup:
        Vrátí seznam pravidel předávaných solveru.
    """
    constraints = [
        AvailabilityConstraint(
            _create_date_shift_restrictions(doctors_data, dates)
        )
    ]

    if any(shift.required_qualifications for shift in shifts):
        constraints.append(QualificationConstraint())

    constraints.extend([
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
    ])

    relationships = data["relationships"]
    required_partners = {
        int(doctor_id): set(partner_ids)
        for doctor_id, partner_ids in (
            relationships["required_partners"].items()
        )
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


def create_scenario(
    hospital, scenario_code, scenarios_data, planning_start_date
):
    """
    Vstup:
        hospital – nemocnice načtená z hospital.json
        scenario_code – označení vybraného scénáře
        scenarios_data – definice scénářů načtené z scenarios.json
        planning_start_date – datum začátku plánovacího období
                              ve formátu YYYY-MM-DD

    Výstup:
        Vrátí nemocnici s vybranými lékaři a směnami a seznam omezení.
    """
    if not isinstance(hospital, Hospital):
        raise TypeError("hospital musí být objekt Hospital.")

    if not isinstance(scenario_code, str):
        raise TypeError("Označení scénáře musí být text.")

    if not isinstance(scenarios_data, dict):
        raise TypeError("Data scénářů musí být slovník.")

    try:
        scenario_data = scenarios_data[scenario_code.strip().upper()]
    except KeyError:
        raise ValueError(f"Scénář {scenario_code} není v konfiguraci.")

    if not isinstance(scenario_data, dict):
        raise TypeError("Definice scénáře musí být slovník.")

    if scenario_data.get("use_hospital_shifts") is True:
        if not hospital.doctors or not hospital.shifts:
            raise ValueError(
                "Vlastní plán vyžaduje lékaře a směny v hospital.json."
            )

        dates = sorted({
            date.fromisoformat(shift.date)
            for shift in hospital.shifts
        })
        constraints = _create_constraints(
            scenario_data["constraints"],
            [],
            dates,
            hospital.shifts
        )
        return hospital, constraints

    try:
        start_date = date.fromisoformat(planning_start_date)
    except (TypeError, ValueError):
        raise ValueError("Počáteční datum musí mít formát YYYY-MM-DD.")

    if start_date.isoformat() != planning_start_date:
        raise ValueError("Počáteční datum musí mít formát YYYY-MM-DD.")

    planning_days = scenario_data["planning_days"]

    if type(planning_days) is not int or planning_days < 1:
        raise ValueError("planning_days musí být kladné celé číslo.")

    required_weekday = scenario_data["start_weekday"]

    if type(required_weekday) is not int or not 0 <= required_weekday <= 6:
        raise ValueError("start_weekday musí být číslo od 0 do 6.")

    if start_date.weekday() != required_weekday:
        raise ValueError(
            "Počáteční datum neodpovídá požadovanému dni v týdnu scénáře."
        )

    dates = [
        start_date + timedelta(days=offset)
        for offset in range(planning_days)
    ]

    doctors_data = scenario_data["doctors"]
    doctors = _create_doctors(doctors_data, hospital.doctors, dates)
    shifts = _create_shifts(scenario_data["shift_patterns"], dates)

    configured_hospital = Hospital(
        name=hospital.name,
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

    return configured_hospital, constraintsfrom datetime import date, timedelta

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
        names – názvy typů směn uvedené v konfiguraci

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
        doctor_data – dočasná omezení jednoho lékaře ve scénáři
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


def _create_doctors(doctor_data_list, hospital_doctors, dates):
    """
    Vstup:
        doctor_data_list – ID aktivních lékařů a jejich dočasná omezení
        hospital_doctors – základní seznam lékařů z nemocnice
        dates – data plánovacího období

    Výstup:
        Vrátí kopie vybraných lékařů s použitými omezeními scénáře.
    """
    hospital_doctors_by_id = {
        doctor.id: doctor for doctor in hospital_doctors
    }
    doctors = []
    selected_ids = set()

    for data in doctor_data_list:
        doctor_id = data["id"]

        if doctor_id in selected_ids:
            raise ValueError("Scénář obsahuje duplicitní ID lékaře.")

        selected_ids.add(doctor_id)

        try:
            original = hospital_doctors_by_id[doctor_id]
        except KeyError:
            raise ValueError(
                f"Lékař s ID {doctor_id} není v souboru hospital.json."
            )

        unavailable_days = set(original.unavailable_days)
        unavailable_days.update(_get_unavailable_days(data, dates))

        allowed_types = set(original.allowed_shift_types)

        if "allowed_shift_types" in data:
            allowed_types.intersection_update(
                _get_shift_types(data["allowed_shift_types"])
            )

        preferred_shifts = set(original.preferred_shifts)

        if "preferred_shifts" in data:
            preferred_shifts = _get_shift_types(data["preferred_shifts"])

        doctors.append(
            Doctor(
                id=original.id,
                name=original.name,
                qualifications=set(original.qualifications),
                unavailable_days=unavailable_days,
                max_shifts=data.get("max_shifts", original.max_shifts),
                min_shifts=data.get("min_shifts", original.min_shifts),
                allowed_shift_types=allowed_types,
                preferred_shifts=preferred_shifts
            )
        )

    if not doctors:
        raise ValueError("Scénář musí obsahovat alespoň jednoho lékaře.")

    return doctors


def _create_shifts(patterns, dates):
    """
    Vstup:
        patterns – vzory směn načtené ze scénáře
        dates – data plánovacího období

    Výstup:
        Vrátí seznam směn vytvořených podle vzorů.
    """
    shifts = []

    for current_date in dates:
        for pattern in patterns:
            if current_date.weekday() not in pattern.get(
                "weekdays",
                range(7)
            ):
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
        doctor_data_list – dočasná omezení typů směn pro lékaře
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
        data – pravidla plánování ze scénáře
        doctors_data – dočasná omezení jednotlivých lékařů
        dates – data plánovacího období
        shifts – vytvořené směny

    Výstup:
        Vrátí seznam pravidel předávaných solveru.
    """
    constraints = [
        AvailabilityConstraint(
            _create_date_shift_restrictions(doctors_data, dates)
        )
    ]

    if any(shift.required_qualifications for shift in shifts):
        constraints.append(QualificationConstraint())

    constraints.extend([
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
    ])

    relationships = data["relationships"]
    required_partners = {
        int(doctor_id): set(partner_ids)
        for doctor_id, partner_ids in (
            relationships["required_partners"].items()
        )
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


def create_scenario(
    hospital, scenario_code, scenarios_data, planning_start_date
):
    """
    Vstup:
        hospital – nemocnice načtená z hospital.json
        scenario_code – označení vybraného scénáře
        scenarios_data – definice scénářů načtené z scenarios.json
        planning_start_date – datum začátku plánovacího období
                              ve formátu YYYY-MM-DD

    Výstup:
        Vrátí nemocnici s vybranými lékaři a směnami a seznam omezení.
    """
    if not isinstance(hospital, Hospital):
        raise TypeError("hospital musí být objekt Hospital.")

    if not isinstance(scenario_code, str):
        raise TypeError("Označení scénáře musí být text.")

    if not isinstance(scenarios_data, dict):
        raise TypeError("Data scénářů musí být slovník.")

    try:
        scenario_data = scenarios_data[scenario_code.strip().upper()]
    except KeyError:
        raise ValueError(f"Scénář {scenario_code} není v konfiguraci.")

    if not isinstance(scenario_data, dict):
        raise TypeError("Definice scénáře musí být slovník.")

    if scenario_data.get("use_hospital_shifts") is True:
        if not hospital.doctors or not hospital.shifts:
            raise ValueError(
                "Vlastní plán vyžaduje lékaře a směny v hospital.json."
            )

        dates = sorted({
            date.fromisoformat(shift.date)
            for shift in hospital.shifts
        })
        constraints = _create_constraints(
            scenario_data["constraints"],
            [],
            dates,
            hospital.shifts
        )
        return hospital, constraints

    try:
        start_date = date.fromisoformat(planning_start_date)
    except (TypeError, ValueError):
        raise ValueError("Počáteční datum musí mít formát YYYY-MM-DD.")

    if start_date.isoformat() != planning_start_date:
        raise ValueError("Počáteční datum musí mít formát YYYY-MM-DD.")

    planning_days = scenario_data["planning_days"]

    if type(planning_days) is not int or planning_days < 1:
        raise ValueError("planning_days musí být kladné celé číslo.")

    required_weekday = scenario_data["start_weekday"]

    if type(required_weekday) is not int or not 0 <= required_weekday <= 6:
        raise ValueError("start_weekday musí být číslo od 0 do 6.")

    if start_date.weekday() != required_weekday:
        raise ValueError(
            "Počáteční datum neodpovídá požadovanému dni v týdnu scénáře."
        )

    dates = [
        start_date + timedelta(days=offset)
        for offset in range(planning_days)
    ]

    doctors_data = scenario_data["doctors"]
    doctors = _create_doctors(doctors_data, hospital.doctors, dates)
    shifts = _create_shifts(scenario_data["shift_patterns"], dates)

    configured_hospital = Hospital(
        name=hospital.name,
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

    return configured_hospital, constraints
