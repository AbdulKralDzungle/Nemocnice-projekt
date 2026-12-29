import json
from datetime import datetime
from pathlib import Path

from models import Hospital, Schedule


def export_schedules(schedules, hospital, path=None):
    """
    Vstup:
        schedules – seznam nalezených rozvrhů
        hospital – nemocnice, pro kterou byly rozvrhy vytvořeny
        path – cílový JSON soubor nebo None pro výchozí cestu

    Výstup:
        Uloží nalezené rozvrhy do JSON souboru a vrátí jeho absolutní cestu.
    """

    if not isinstance(schedules, (list, tuple)):
        raise TypeError("Rozvrhy musí být zadány jako seznam nebo tuple.")

    if not isinstance(hospital, Hospital):
        raise TypeError("hospital musí být objekt Hospital.")

    for schedule in schedules:
        if not isinstance(schedule, Schedule):
            raise TypeError("Seznam obsahuje neplatný rozvrh.")

    if path is None:
        output_path = (
            Path(__file__).resolve().parent
            / "data"
            / "results.json"
        )
    else:
        if not isinstance(path, (str, Path)):
            raise TypeError("Cesta k souboru musí být text nebo Path.")

        if not str(path).strip():
            raise ValueError("Cesta k souboru nesmí být prázdná.")

        output_path = Path(path).expanduser()

    export_data = {
        "hospital": hospital.name,
        "planning_days": hospital.planning_days,
        "exported_at": datetime.now().astimezone().isoformat(
            timespec="seconds"
        ),
        "solution_count": len(schedules),
        "solutions": []
    }

    for index, schedule in enumerate(schedules, start=1):
        assignments = []

        for assignment in sorted(
            schedule.assignments,
            key=lambda item: (
                item.shift.date,
                item.shift.shift_type.value
            )
        ):
            assignments.append({
                "date": assignment.shift.date,
                "shift_type": assignment.shift.shift_type.name,
                "required_doctors": assignment.shift.required_doctors,
                "doctors": [
                    {
                        "id": doctor.id,
                        "name": doctor.name
                    }
                    for doctor in assignment.doctors
                ]
            })

        export_data["solutions"].append({
            "number": index,
            "is_complete": schedule.is_complete(hospital),
            "assignments": assignments
        })

    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(export_data, file, ensure_ascii=False, indent=4)
        file.write("\n")

    return str(output_path.resolve())
