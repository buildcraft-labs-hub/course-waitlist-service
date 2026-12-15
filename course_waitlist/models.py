"""Domain models and shared identifier validation for the course waitlist service."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

MAX_ID_LENGTH = 64


def is_valid_identifier(value: object) -> bool:
    """Return True if value is a printable, trimmed, non-empty str within MAX_ID_LENGTH.

    Rejects non-strings, empty or whitespace-only values, leading/trailing spaces, and
    non-printable characters (control chars, CR/LF/tabs, ANSI escapes, Unicode line
    separators) without raising for any input type.
    """
    if not isinstance(value, str):
        return False
    if not (1 <= len(value) <= MAX_ID_LENGTH):
        return False
    if value != value.strip():
        return False
    return value.isprintable()


def require_identifier(value: object, field: str) -> str:
    """Validate an offering-level identifier or raise ValueError without echoing input."""
    if not isinstance(value, str) or not is_valid_identifier(value):
        raise ValueError(f"invalid {field}")
    return value


class EnrollmentStatus(Enum):
    """Outcome codes returned by state-changing operations on an offering."""

    ENROLLED = "ENROLLED"
    WAITLISTED = "WAITLISTED"
    ALREADY_ENROLLED = "ALREADY_ENROLLED"
    ALREADY_WAITLISTED = "ALREADY_WAITLISTED"
    PREREQUISITE_FAILED = "PREREQUISITE_FAILED"
    DROPPED = "DROPPED"
    DROPPED_AND_PROMOTED = "DROPPED_AND_PROMOTED"
    DROPPED_FROM_WAITLIST = "DROPPED_FROM_WAITLIST"
    NOT_ENROLLED = "NOT_ENROLLED"
    INVALID_INPUT = "INVALID_INPUT"
    UPDATED = "UPDATED"


class InvariantError(Exception):
    """Raised when verify_invariants() detects a broken offering invariant."""


@dataclass(frozen=True)
class OperationResult:
    """Immutable result contract returned by enroll, drop, and set_completed_courses."""

    status: EnrollmentStatus
    learner_id: str | None
    message: str
    promoted_learner_id: str | None = None
    skipped_learner_ids: tuple[str, ...] = ()
    waitlist_position: int | None = None


@dataclass(frozen=True)
class OfferingSnapshot:
    """Immutable point-in-time view of an offering's configuration, roster, and waitlist."""

    offering_id: str
    capacity: int
    required_prerequisite: str | None
    enrolled: tuple[str, ...]
    waitlist: tuple[str, ...]

    @property
    def open_seats(self) -> int:
        """Return the number of unfilled seats in the offering."""
        return self.capacity - len(self.enrolled)
