from datetime import date
import json

from models import (
    Doctor,
    Shift,
    Hospital,
    ShiftType,
    SearchConfig,
    SearchMode
)


def _load_json(path):
    """
    Vstup:
        path – cesta ke konfiguračnímu JSON souboru

    Výstup:
        Vrací načtená data nebo vyvolá chybu při neplatném souboru.
    """
    try:
        with open(path, "r", encoding="utf-8") as file:
            data = json.load(file)
    except json.JSONDecodeError as error:
        raise ValueError("Konfigurační soubor obsahuje neplatný JSON.") from error

    if not isinstance(data, dict):
        raise ValueError("Kořenová data musí být JSON objekt.")

    return data


def _get_section(data, section):
    """
    Vstup:
        data – načtená JSON data
        section – název požadované části konfigurace

    Výstup:
        Vrací požadovanou část konfigurace.
    """
    if section in data:
        data = data[section]

    if not isinstance(data, dict):
        raise ValueError(f"Část konfigurace '{section}' musí být objekt.")

    return data


def load_hospital(path):
    """
    Vstup:
        path – cesta k JSON souboru nemocnice

    Výstup:
        Vytvoří nemocnici podle načtených a ověřených údajů.
    """
    data = _get_section(_load_json(path), "hospital")

    try:
        doctors = []

        for doctor_data in data["doctors"]:
            allowed_types = {
                ShiftType[item]
                for item in doctor_data.get(
                    "allowed_shift_types",
                    ["DAY", "NIGHT"]
                )
            }

            preferred_types = {
                ShiftType[item]
                for item in doctor_data.get("preferred_shifts", [])
            }

            doctor = Doctor(
                id=doctor_data["id"],
                name=doctor_data["name"],
                qualifications=set(doctor_data.get("qualifications", [])),
                unavailable_days=set(
                    doctor_data.get("unavailable_days", [])
                ),
                max_shifts=doctor_data.get("max_shifts"),
                min_shifts=doctor_data.get("min_shifts", 0),
                allowed_shift_types=allowed_types,
                preferred_shifts=preferred_types
            )

            doctors.append(doctor)

        shifts = []

        for shift_data in data["shifts"]:
            shift = Shift(
                date=shift_data["date"],
                shift_type=ShiftType[shift_data["shift_type"]],
                required_doctors=shift_data["required_doctors"],
                required_qualifications=set(
                    shift_data.get("required_qualifications", [])
                )
            )

            shifts.append(shift)

        hospital = Hospital(
            name=data["name"],
            doctors=doctors,
            shifts=shifts,
            planning_days=data.get("planning_days")
        )

    except KeyError as error:
        raise ValueError(
            f"V konfiguraci nemocnice chybí údaj: {error.args[0]}."
        ) from error
    except (TypeError, ValueError) as error:
        raise ValueError(f"Neplatná konfigurace nemocnice: {error}") from error

    return hospital


def load_settings(path):
    """
    Vstup:
        path – cesta k JSON souboru nastavení

    Výstup:
        Vytvoří konfiguraci vyhledávání podle načtených údajů.
    """
    data = _get_section(_load_json(path), "settings")

    try:
        config = SearchConfig(
            mode=SearchMode[data["mode"]],
            worker_count=data["worker_count"],
            solution_limit=data.get("solution_limit"),
            timeout_seconds=data.get("timeout_seconds")
        )
    except KeyError as error:
        raise ValueError(
            f"V nastavení chybí údaj: {error.args[0]}."
        ) from error
    except (TypeError, ValueError) as error:
        raise ValueError(f"Neplatné nastavení vyhledávání: {error}") from error

    return config


def _hospital_to_dict(hospital):
    """
    Vstup:
        hospital – nemocnice určená k uložení

    Výstup:
        Vrací nemocnici převedenou na slovník.
    """
    doctors = []

    for doctor in hospital.doctors:
        doctors.append({
            "id": doctor.id,
            "name": doctor.name,
            "qualifications": sorted(doctor.qualifications),
            "unavailable_days": sorted(doctor.unavailable_days),
            "max_shifts": doctor.max_shifts,
            "min_shifts": doctor.min_shifts,
            "allowed_shift_types": sorted(
                shift.name for shift in doctor.allowed_shift_types
            ),
            "preferred_shifts": sorted(
                shift.name for shift in doctor.preferred_shifts
            )
        })

    shifts = []

    for shift in hospital.shifts:
        shifts.append({
            "date": shift.date,
            "shift_type": shift.shift_type.name,
            "required_doctors": shift.required_doctors,
            "required_qualifications": sorted(
                shift.required_qualifications
            )
        })

    return {
        "name": hospital.name,
        "planning_days": hospital.planning_days,
        "doctors": doctors,
        "shifts": shifts
    }


def _settings_to_dict(config):
    """
    Vstup:
        config – nastavení vyhledávání

    Výstup:
        Vrací nastavení převedené na slovník.
    """
    return {
        "mode": config.mode.name,
        "worker_count": config.worker_count,
        "solution_limit": config.solution_limit,
        "timeout_seconds": config.timeout_seconds
    }


def save_configuration(hospital, config, path):
    """
    Vstup:
        hospital – nemocnice určená k uložení
        config – nastavení vyhledávání
        path – cesta k výstupnímu JSON souboru

    Výstup:
        Uloží nemocnici a nastavení do jednoho JSON souboru.
    """
    if not isinstance(hospital, Hospital):
        raise TypeError("hospital musí být objekt Hospital.")

    if not isinstance(config, SearchConfig):
        raise TypeError("config musí být objekt SearchConfig.")

    if not validate_configuration(hospital, config):
        raise ValueError("Konfigurace nemocnice není platná.")

    data = {
        "hospital": _hospital_to_dict(hospital),
        "settings": _settings_to_dict(config)
    }

    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=4)


def validate_configuration(hospital, config):
    """
    Vstup:
        hospital – nemocnice s lékaři a směnami
        config – nastavení vyhledávání

    Výstup:
        Vrací True, pokud lze podle konfigurace sestavit rozvrh.
    """
    if not isinstance(hospital, Hospital):
        return False

    if not isinstance(config, SearchConfig):
        return False

    if not hospital.shifts:
        return hospital.planning_days is None

    if not hospital.doctors:
        return False

    if hospital.planning_days is not None:
        planned_dates = {
            shift.date for shift in hospital.shifts
        }

        if len(planned_dates) != hospital.planning_days:
            return False

    available_qualifications = set()

    for doctor in hospital.doctors:
        available_qualifications.update(doctor.qualifications)

    for shift in hospital.shifts:
        if shift.required_doctors > len(hospital.doctors):
            return False

        if not shift.required_qualifications.issubset(
            available_qualifications
        ):
            return False

    return True

def load_scenarios(path: str) -> dict:
    """
    Vstup:
        path – cesta k souboru se scénáři

    Výstup:
        Vrátí načtené definice scénářů.
    """
    data = _load_json(path)

    if not data:
        raise ValueError("Soubor se scénáři je prázdný.")

    return data


def load_planning_start_date(path: str) -> str:
    """
    Vstup:
        path – cesta k souboru nastavení

    Výstup:
        Vrátí ověřené počáteční datum plánování.
    """
    data = _load_json(path)
    settings = _get_section(data, "settings")
    planning_start_date = settings.get("planning_start_date")

    if not isinstance(planning_start_date, str):
        raise ValueError(
            "V settings.json chybí planning_start_date. Oprav konfiguraci."
        )

    try:
        parsed_date = date.fromisoformat(planning_start_date)
    except ValueError:
        raise ValueError(
            "planning_start_date musí mít formát YYYY-MM-DD. Oprav konfiguraci."
        )

    if parsed_date.isoformat() != planning_start_date:
        raise ValueError(
            "planning_start_date musí mít formát YYYY-MM-DD. Oprav konfiguraci."
        )

    return planning_start_date
