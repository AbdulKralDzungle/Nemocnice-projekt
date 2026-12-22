from dataclasses import dataclass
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


@dataclass
class Doctor:
    id: int
    name: str
    qualifications: set
    unavailable_days: set
    max_shifts: int | None


@dataclass
class Shift:
    date: str
    shift_type: ShiftType
    required_doctors: int
    required_qualifications: set


@dataclass
class Assignment:
    shift: Shift
    doctors: list[Doctor]


@dataclass
class Schedule:
    assignments: list[Assignment]

    def add_assignment(self, assignment: Assignment) -> None: ...

    def is_complete(self) -> bool: ...

    def get_doctor_assignments(self, doctor: Doctor) -> list: ...


@dataclass
class Hospital:
    name: str
    doctors: list[Doctor]
    shifts: list[Shift]


@dataclass
class SearchConfig:
    mode: SearchMode
    worker_count: int
    solution_limit: int | None
    timeout_seconds: float | None
</CodeBlock>

## `constraints.py` – pravidla plánování

Tady budou všechna omezení, která musí rozpis splňovat.

Použil bych jednoduchý Strategy Pattern. Každé pravidlo implementuje stejné rozhraní.

```python
from abc import ABC, abstractmethod


class BaseConstraint(ABC):

    @abstractmethod
    def is_valid(self, schedule, assignment, hospital) -> bool:
        ...

    @abstractmethod
    def is_complete(self, schedule, hospital) -> bool:
        ...


class AvailabilityConstraint(BaseConstraint):

    def is_valid(self, schedule, assignment, hospital) -> bool: ...
    def is_complete(self, schedule, hospital) -> bool: ...


class QualificationConstraint(BaseConstraint):

    def is_valid(self, schedule, assignment, hospital) -> bool: ...
    def is_complete(self, schedule, hospital) -> bool: ...


class WorkloadConstraint(BaseConstraint):

    def is_valid(self, schedule, assignment, hospital) -> bool: ...
    def is_complete(self, schedule, hospital) -> bool: ...


class RestConstraint(BaseConstraint):

    def is_valid(self, schedule, assignment, hospital) -> bool: ...
    def is_complete(self, schedule, hospital) -> bool: ...


class RelationshipConstraint(BaseConstraint):

    def is_valid(self, schedule, assignment, hospital) -> bool: ...
    def is_complete(self, schedule, hospital) -> bool: ...
