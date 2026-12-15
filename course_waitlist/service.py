"""Thread-safe single-offering course enrollment and FIFO waitlist service."""

from __future__ import annotations

from collections import deque
from collections.abc import Iterable
from threading import RLock

from course_waitlist.models import (
    EnrollmentStatus,
    InvariantError,
    OfferingSnapshot,
    OperationResult,
    is_valid_identifier,
    require_identifier,
)


def _invalid_learner_result() -> OperationResult:
    return OperationResult(
        status=EnrollmentStatus.INVALID_INPUT,
        learner_id=None,
        message="Invalid learner_id.",
    )


def _invalid_courses_result() -> OperationResult:
    return OperationResult(
        status=EnrollmentStatus.INVALID_INPUT,
        learner_id=None,
        message="Invalid courses.",
    )


class CourseWaitlistService:
    """Manages enrollment, drops, and FIFO waitlist promotion for one course offering.

    All state transitions and inspections are serialized per offering by a re-entrant
    lock. Eligibility is computed dynamically from completed_courses with no separate
    boolean flag, and ineligible waitlisted learners are skipped and permanently removed
    during seat promotion (SKIP-AND-REMOVE).
    """

    def __init__(
        self,
        offering_id: str,
        capacity: int,
        required_prerequisite: str | None = None,
    ) -> None:
        """Initialize a single course offering; raises ValueError on invalid config."""
        self._offering_id = require_identifier(offering_id, "offering_id")
        # Reject bool explicitly because bool is a subclass of int in Python.
        if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity < 0:
            raise ValueError("invalid capacity")
        self._capacity = capacity

        if required_prerequisite is not None:
            require_identifier(required_prerequisite, "required_prerequisite")
        self._required_prerequisite = required_prerequisite

        self._lock = RLock()
        # Use dict keys as an insertion-ordered set for deterministic snapshot ordering.
        self._enrolled: dict[str, None] = {}
        self._waitlist: deque[str] = deque()
        self._completed: dict[str, set[str]] = {}

    @property
    def offering_id(self) -> str:
        """Return the configured course offering identifier."""
        return self._offering_id

    @property
    def capacity(self) -> int:
        """Return the maximum number of enrolled seats (0 means waitlist-only)."""
        return self._capacity

    @property
    def required_prerequisite(self) -> str | None:
        """Return the single required prerequisite course code, or None if unrestricted."""
        return self._required_prerequisite

    def _is_eligible(self, learner_id: str) -> bool:
        # Caller must hold self._lock.
        if self._required_prerequisite is None:
            return True
        return self._required_prerequisite in self._completed.get(learner_id, frozenset())

    def set_completed_courses(
        self,
        learner_id: str,
        courses: Iterable[str],
    ) -> OperationResult:
        """Atomically validate and replace a learner's completed-course set.

        Rejects invalid learner IDs, None, bare str/bytes, non-iterables, failing
        iterators, and invalid course codes with INVALID_INPUT without mutating state.
        """
        if not is_valid_identifier(learner_id):
            return _invalid_learner_result()
        # Reject str/bytes before iteration so "CS-101" is not split into characters.
        if courses is None or isinstance(courses, (str, bytes, bytearray)):
            return _invalid_courses_result()

        try:
            raw_courses = list(courses)
        except (TypeError, ValueError):
            return _invalid_courses_result()

        if not all(is_valid_identifier(course) for course in raw_courses):
            return _invalid_courses_result()

        with self._lock:
            self._completed[learner_id] = set(raw_courses)

        return OperationResult(
            status=EnrollmentStatus.UPDATED,
            learner_id=learner_id,
            message=f"Completed courses recorded for {learner_id}.",
        )

    def enroll(self, learner_id: str) -> OperationResult:
        """Enroll an eligible learner or append to the FIFO waitlist when at capacity.

        Duplicate enrollments preserve existing membership and waitlist position; failed
        prerequisite checks return PREREQUISITE_FAILED without waitlisting.
        """
        if not is_valid_identifier(learner_id):
            return _invalid_learner_result()

        with self._lock:
            if learner_id in self._enrolled:
                return OperationResult(
                    status=EnrollmentStatus.ALREADY_ENROLLED,
                    learner_id=learner_id,
                    message=f"{learner_id} is already enrolled.",
                )

            if learner_id in self._waitlist:
                position = self._waitlist.index(learner_id) + 1
                return OperationResult(
                    status=EnrollmentStatus.ALREADY_WAITLISTED,
                    learner_id=learner_id,
                    message=f"{learner_id} is already waitlisted at position {position}.",
                    waitlist_position=position,
                )

            if not self._is_eligible(learner_id):
                return OperationResult(
                    status=EnrollmentStatus.PREREQUISITE_FAILED,
                    learner_id=learner_id,
                    message=f"{learner_id} has not completed {self._required_prerequisite}.",
                )

            if len(self._enrolled) < self._capacity:
                self._enrolled[learner_id] = None
                return OperationResult(
                    status=EnrollmentStatus.ENROLLED,
                    learner_id=learner_id,
                    message=f"{learner_id} enrolled.",
                )

            self._waitlist.append(learner_id)
            position = len(self._waitlist)
            return OperationResult(
                status=EnrollmentStatus.WAITLISTED,
                learner_id=learner_id,
                message=f"{learner_id} waitlisted at position {position}.",
                waitlist_position=position,
            )

    def drop(self, learner_id: str) -> OperationResult:
        """Drop a learner from enrollment or the waitlist, promoting FIFO if applicable.

        Waitlist self-drops return DROPPED_FROM_WAITLIST without freeing a seat. Enrolled
        drops apply SKIP-AND-REMOVE via plan-then-apply: ineligible head candidates are
        removed and recorded in skipped_learner_ids; if none remain eligible, the seat
        stays open and DROPPED is returned.
        """
        if not is_valid_identifier(learner_id):
            return _invalid_learner_result()

        with self._lock:
            if learner_id in self._waitlist:
                self._waitlist.remove(learner_id)
                return OperationResult(
                    status=EnrollmentStatus.DROPPED_FROM_WAITLIST,
                    learner_id=learner_id,
                    message=f"{learner_id} removed from waitlist.",
                )

            if learner_id not in self._enrolled:
                return OperationResult(
                    status=EnrollmentStatus.NOT_ENROLLED,
                    learner_id=learner_id,
                    message=f"{learner_id} is not enrolled or waitlisted.",
                )

            # ── 1. Plan (scan FIFO waitlist head-first without mutating state)
            skipped: list[str] = []
            promoted: str | None = None
            for candidate in self._waitlist:
                if self._is_eligible(candidate):
                    promoted = candidate
                    break
                skipped.append(candidate)

            # ── 2. Apply (commit drop, prefix removals, and promotion atomically)
            del self._enrolled[learner_id]
            pop_count = len(skipped) + (1 if promoted is not None else 0)
            for _ in range(pop_count):
                self._waitlist.popleft()

            if promoted is not None:
                self._enrolled[promoted] = None
                return OperationResult(
                    status=EnrollmentStatus.DROPPED_AND_PROMOTED,
                    learner_id=learner_id,
                    message=f"{learner_id} dropped; {promoted} promoted.",
                    promoted_learner_id=promoted,
                    skipped_learner_ids=tuple(skipped),
                )

            return OperationResult(
                status=EnrollmentStatus.DROPPED,
                learner_id=learner_id,
                message=f"{learner_id} dropped; seat left open.",
                skipped_learner_ids=tuple(skipped),
            )

    def get_status(self) -> OfferingSnapshot:
        """Return an immutable snapshot of enrolled learners, waitlist, and open seats."""
        with self._lock:
            return OfferingSnapshot(
                offering_id=self._offering_id,
                capacity=self._capacity,
                required_prerequisite=self._required_prerequisite,
                enrolled=tuple(self._enrolled),
                waitlist=tuple(self._waitlist),
            )

    def verify_invariants(self) -> None:
        """Verify all offering invariants under lock, raising InvariantError if broken."""
        with self._lock:
            if len(self._enrolled) > self._capacity:
                raise InvariantError("enrolled count exceeds capacity")
            if not set(self._enrolled).isdisjoint(self._waitlist):
                raise InvariantError("learner appears in both enrolled and waitlist")
            if len(self._waitlist) != len(set(self._waitlist)):
                raise InvariantError("duplicate learner in waitlist")
            if len(self._enrolled) < self._capacity and self._waitlist:
                raise InvariantError("open seat coexists with non-empty waitlist")
