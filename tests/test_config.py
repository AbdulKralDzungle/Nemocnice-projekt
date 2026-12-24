
import json
import os
import tempfile
import unittest

from models import (
    Doctor,
    Shift,
    Hospital,
    ShiftType,
    SearchConfig,
    SearchMode
)

from config import (
    load_hospital,
    load_settings,
    save_configuration,
    validate_configuration
)


class TestConfig(unittest.TestCase):
    """Testy načítání, ukládání a ověřování konfigurace."""

    def setUp(self):
        self.doctor = Doctor(
            1,
            "Adam",
            qualifications={"chirurgie"}
        )

        self.shift = Shift(
            "2026-12-25",
            ShiftType.DAY,
            1,
            {"chirurgie"}
        )

        self.hospital = Hospital(
            "Testovací nemocnice",
            [self.doctor],
            [self.shift],
            planning_days=1
        )

        self.config = SearchConfig(
            SearchMode.LIMIT,
            2,
            solution_limit=5
        )

        self.temp_directory = tempfile.TemporaryDirectory()

        self.hospital_path = os.path.join(
            self.temp_directory.name,
            "hospital.json"
        )

        self.settings_path = os.path.join(
            self.temp_directory.name,
            "settings.json"
        )

        self.configuration_path = os.path.join(
            self.temp_directory.name,
            "configuration.json"
        )

    def tearDown(self):
        self.temp_directory.cleanup()

    def test_load_hospital(self):
        """Načte nemocnici z JSON souboru."""
        data = {
            "name": "Testovací nemocnice",
            "planning_days": 1,
            "doctors": [
                {
                    "id": 1,
                    "name": "Adam",
                    "qualifications": ["chirurgie"]
                }
            ],
            "shifts": [
                {
                    "date": "2026-12-25",
                    "shift_type": "DAY",
                    "required_doctors": 1,
                    "required_qualifications": ["chirurgie"]
                }
            ]
        }

        with open(self.hospital_path, "w", encoding="utf-8") as file:
            json.dump(data, file)

        hospital = load_hospital(self.hospital_path)

        self.assertEqual(hospital.name, "Testovací nemocnice")
        self.assertEqual(len(hospital.doctors), 1)
        self.assertEqual(len(hospital.shifts), 1)
        self.assertEqual(
            hospital.doctors[0].qualifications,
            {"chirurgie"}
        )

    def test_load_settings(self):
        """Načte nastavení vyhledávání z JSON souboru."""
        data = {
            "mode": "LIMIT",
            "worker_count": 2,
            "solution_limit": 5,
            "timeout_seconds": None
        }

        with open(self.settings_path, "w", encoding="utf-8") as file:
            json.dump(data, file)

        config = load_settings(self.settings_path)

        self.assertEqual(config.mode, SearchMode.LIMIT)
        self.assertEqual(config.worker_count, 2)
        self.assertEqual(config.solution_limit, 5)

    def test_save_and_load_configuration(self):
        """Uloží nemocnici a nastavení a znovu je načte."""
        save_configuration(
            self.hospital,
            self.config,
            self.configuration_path
        )

        hospital = load_hospital(self.configuration_path)
        config = load_settings(self.configuration_path)

        self.assertEqual(hospital.name, self.hospital.name)
        self.assertEqual(len(hospital.doctors), 1)
        self.assertEqual(len(hospital.shifts), 1)
        self.assertEqual(config.mode, self.config.mode)
        self.assertEqual(config.worker_count, self.config.worker_count)
        self.assertEqual(config.solution_limit, self.config.solution_limit)

    def test_invalid_hospital_file(self):
        """Odmítne neplatný JSON soubor."""
        with open(self.hospital_path, "w", encoding="utf-8") as file:
            file.write("{neplatny json")

        with self.assertRaises(ValueError):
            load_hospital(self.hospital_path)

    def test_missing_hospital_field(self):
        """Odmítne nemocnici s chybějícím povinným údajem."""
        data = {
            "doctors": [],
            "shifts": []
        }

        with open(self.hospital_path, "w", encoding="utf-8") as file:
            json.dump(data, file)

        with self.assertRaises(ValueError):
            load_hospital(self.hospital_path)

    def test_invalid_settings(self):
        """Odmítne neplatný režim vyhledávání."""
        data = {
            "mode": "UNKNOWN",
            "worker_count": 2
        }

        with open(self.settings_path, "w", encoding="utf-8") as file:
            json.dump(data, file)

        with self.assertRaises(ValueError):
            load_settings(self.settings_path)

    def test_validate_configuration(self):
        """Ověří správnou konfiguraci nemocnice a vyhledávání."""
        self.assertTrue(
            validate_configuration(self.hospital, self.config)
        )

    def test_invalid_configuration(self):
        """Odmítne směnu s vyšším počtem lékařů, než má nemocnice."""
        shift = Shift(
            "2026-12-25",
            ShiftType.DAY,
            2
        )

        hospital = Hospital(
            "Testovací nemocnice",
            [self.doctor],
            [shift],
            planning_days=1
        )

        self.assertFalse(
            validate_configuration(hospital, self.config)
        )


if __name__ == "__main__":
    unittest.main()

