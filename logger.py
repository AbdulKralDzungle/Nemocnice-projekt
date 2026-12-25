from datetime import datetime
import os


class AppLogger:

    def __init__(self, log_file: str, lock=None):
        """
        Vstup:
            log_file – cesta k souboru s logy
            lock – sdílený zámek pro zápis z více procesů

        Výstup:
            Vytvoří logger s ověřenou cestou a volitelným zámkem.
        """

        self.log_file = log_file
        self.lock = lock

    @property
    def log_file(self):
        return self._log_file

    @log_file.setter
    def log_file(self, value):
        if not isinstance(value, str):
            raise TypeError("Cesta k logovacímu souboru musí být text.")

        if not value.strip():
            raise ValueError("Cesta k logovacímu souboru nesmí být prázdná.")

        self._log_file = value

    @property
    def lock(self):
        return self._lock

    @lock.setter
    def lock(self, value):
        if value is not None:
            acquire = getattr(value, "acquire", None)
            release = getattr(value, "release", None)

            if not callable(acquire) or not callable(release):
                raise TypeError(
                    "Zámek musí poskytovat metody acquire() a release()."
                )

        self._lock = value

    def info(self, message: str) -> None:
        """
        Vstup:
            message – informační zpráva

        Výstup:
            Zapíše informační zprávu do logovacího souboru.
        """

        self._write("INFO", message)

    def warning(self, message: str) -> None:
        """
        Vstup:
            message – varovná zpráva

        Výstup:
            Zapíše varovnou zprávu do logovacího souboru.
        """

        self._write("WARNING", message)

    def error(self, message: str) -> None:
        """
        Vstup:
            message – chybová zpráva

        Výstup:
            Zapíše chybovou zprávu do logovacího souboru.
        """

        self._write("ERROR", message)

    def log_worker(self, worker_id: int, message: str) -> None:
        """
        Vstup:
            worker_id – kladné ID pracovního procesu
            message – zpráva o činnosti procesu

        Výstup:
            Zapíše činnost pracovního procesu do logovacího souboru.
        """

        if type(worker_id) is not int or worker_id < 1:
            raise ValueError(
                "ID pracovního procesu musí být kladné celé číslo."
            )

        self._validate_message(message)
        self._write("WORKER", f"{worker_id} | {message}")

    def log_solution(self, solution_id: int) -> None:
        """
        Vstup:
            solution_id – kladné ID nalezeného řešení

        Výstup:
            Zapíše informaci o nalezeném řešení do logovacího souboru.
        """

        if type(solution_id) is not int or solution_id < 1:
            raise ValueError("ID řešení musí být kladné celé číslo.")

        self._write("SOLUTION", str(solution_id))

    def _validate_message(self, message: str) -> None:
        if not isinstance(message, str):
            raise TypeError("Zpráva musí být text.")

        if not message.strip():
            raise ValueError("Zpráva nesmí být prázdná.")

    def _write(self, level: str, message: str) -> None:
        self._validate_message(message)

        timestamp = datetime.now().astimezone().isoformat(
            timespec="seconds"
        )

        safe_message = message.replace("\r", "\\r").replace("\n", "\\n")
        line = f"{timestamp} | {level} | {safe_message}\n"

        current_lock = self.lock

        if current_lock is not None:
            current_lock.acquire()

        try:
            with open(self.log_file, "a", encoding="utf-8") as file:
                file.write(line)
                file.flush()
                os.fsync(file.fileno())
        finally:
            if current_lock is not None:
                current_lock.release()
