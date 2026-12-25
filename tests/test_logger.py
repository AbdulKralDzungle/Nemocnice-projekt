import os
import tempfile
import unittest

from logger import AppLogger


class FakeLock:

    def __init__(self):
        self.acquired = False

    def acquire(self):
        self.acquired = True

    def release(self):
        self.acquired = False


class TestAppLogger(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.log_file = os.path.join(
            self.temp_dir.name,
            "application.log"
        )
        self.logger = AppLogger(self.log_file)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_write_log_levels(self):
        self.logger.info("Start aplikace")
        self.logger.warning("Varování")
        self.logger.error("Chyba")

        with open(self.log_file, "r", encoding="utf-8") as file:
            lines = file.readlines()

        self.assertEqual(len(lines), 3)
        self.assertIn("| INFO | Start aplikace", lines[0])
        self.assertIn("| WARNING | Varování", lines[1])
        self.assertIn("| ERROR | Chyba", lines[2])

    def test_log_is_appended(self):
        self.logger.info("První zpráva")

        another_logger = AppLogger(self.log_file)
        another_logger.info("Druhá zpráva")

        with open(self.log_file, "r", encoding="utf-8") as file:
            lines = file.readlines()

        self.assertEqual(len(lines), 2)

    def test_log_worker(self):
        self.logger.log_worker(2, "Proces spuštěn")

        with open(self.log_file, "r", encoding="utf-8") as file:
            content = file.read()

        self.assertIn("| WORKER | 2 | Proces spuštěn", content)

    def test_log_solution(self):
        self.logger.log_solution(5)

        with open(self.log_file, "r", encoding="utf-8") as file:
            content = file.read()

        self.assertIn("| SOLUTION | 5", content)

    def test_invalid_log_file(self):
        with self.assertRaises(ValueError):
            self.logger.log_file = ""

        with self.assertRaises(TypeError):
            self.logger.log_file = 10

    def test_invalid_message(self):
        with self.assertRaises(ValueError):
            self.logger.info(" ")

        with self.assertRaises(TypeError):
            self.logger.info(10)

    def test_invalid_worker_id(self):
        with self.assertRaises(ValueError):
            self.logger.log_worker(0, "Zpráva")

    def test_invalid_solution_id(self):
        with self.assertRaises(ValueError):
            self.logger.log_solution(0)

    def test_lock_is_released_after_write(self):
        lock = FakeLock()
        logger = AppLogger(self.log_file, lock)

        logger.info("Zpráva")

        self.assertFalse(lock.acquired)

    def test_lock_is_released_after_error(self):
        lock = FakeLock()

        missing_file = os.path.join(
            self.temp_dir.name,
            "missing",
            "application.log"
        )

        logger = AppLogger(missing_file, lock)

        with self.assertRaises(FileNotFoundError):
            logger.info("Zpráva")

        self.assertFalse(lock.acquired)

    def test_lock_validation(self):
        with self.assertRaises(TypeError):
            self.logger.lock = object()


if __name__ == "__main__":
    unittest.main()
