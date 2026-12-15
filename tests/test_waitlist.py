"""Spec-derived unit, system/concurrency, and regression tests for CourseWaitlistService."""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Iterable
from dataclasses import FrozenInstanceError
from pathlib import Path
from threading import Barrier, Thread

import pytest

from course_waitlist import (
    CourseWaitlistService,
    EnrollmentStatus,
    InvariantError,
)

REPO_ROOT = Path(__file__).resolve().parent.parent

INVALID_IDENTIFIERS: tuple[object, ...] = (
    "",
    "   ",
    " L1",
    "L1 ",
    "L" * 65,
    "L1\n",
    "L1\r",
    "L1\t",
    "L1\x1b[31m",
    "L1\u2028",
    None,
    123,
    b"L1",
)

EXPECTED_DEMO_LINES: tuple[str, ...] = (
    "=== Course Waitlist Demo: CS-301 (capacity=2, prerequisite=CS-101) ===",
    "[1] Initialize offering and record completed courses",
    "    set_completed_courses(L1) -> UPDATED",
    "    set_completed_courses(L2) -> UPDATED",
    "    set_completed_courses(L3) -> UPDATED",
    "    set_completed_courses(L4) -> UPDATED",
    "    set_completed_courses(L5) -> UPDATED",
    "    set_completed_courses(L6) -> UPDATED",
    "[2] Enroll L1 and L2 (seats available)",
    "    enroll(L1) -> ENROLLED",
    "    enroll(L2) -> ENROLLED",
    "    state: enrolled=[L1, L2] waitlist=[] seats=2/2",
    "[3] Enroll L3 without the prerequisite",
    "    enroll(L3) -> PREREQUISITE_FAILED",
    "    state: enrolled=[L1, L2] waitlist=[] seats=2/2",
    "[4] Enroll L4, L5, L6 while full",
    "    enroll(L4) -> WAITLISTED | position=1",
    "    enroll(L5) -> WAITLISTED | position=2",
    "    enroll(L6) -> WAITLISTED | position=3",
    "    state: enrolled=[L1, L2] waitlist=[L4, L5, L6] seats=2/2",
    "[5] Duplicate enrollment requests",
    "    enroll(L1) -> ALREADY_ENROLLED",
    "    enroll(L4) -> ALREADY_WAITLISTED | position=1",
    "    state: enrolled=[L1, L2] waitlist=[L4, L5, L6] seats=2/2",
    "[6] L5 drops from the waitlist",
    "    drop(L5) -> DROPPED_FROM_WAITLIST",
    "    state: enrolled=[L1, L2] waitlist=[L4, L6] seats=2/2",
    "[7] L4 loses the prerequisite while waiting",
    "    set_completed_courses(L4) -> UPDATED",
    "    state: enrolled=[L1, L2] waitlist=[L4, L6] seats=2/2",
    "[8] L1 drops; L4 is skipped and removed, L6 is promoted",
    "    drop(L1) -> DROPPED_AND_PROMOTED | promoted=L6 | skipped=[L4]",
    "    state: enrolled=[L2, L6] waitlist=[] seats=2/2",
    "[9] Repeated and unknown drops",
    "    drop(L1) -> NOT_ENROLLED",
    "    drop(L999) -> NOT_ENROLLED",
    "    state: enrolled=[L2, L6] waitlist=[] seats=2/2",
    "[10] Verify invariants",
    "    verify_invariants() -> OK",
    "    final state: enrolled=[L2, L6] waitlist=[] seats=2/2",
    "=== Demo complete ===",
)


def make_service(
    capacity: int = 2,
    prerequisite: str | None = "CS-101",
    eligible: Iterable[str] = (),
    ineligible: Iterable[str] = (),
) -> CourseWaitlistService:
    """Create a CS-301 offering and seed eligible and ineligible learners."""
    service = CourseWaitlistService("CS-301", capacity, prerequisite)
    for learner_id in eligible:
        courses = [prerequisite] if prerequisite is not None else []
        res = service.set_completed_courses(learner_id, courses)
        assert res.status is EnrollmentStatus.UPDATED
    for learner_id in ineligible:
        res = service.set_completed_courses(learner_id, [])
        assert res.status is EnrollmentStatus.UPDATED
    return service


class TestUnitEnrollmentAndDrops:
    """Unit-level checks for enrollment, validation, prerequisites, and drops."""

    def test_enroll_with_capacity_succeeds(self) -> None:
        """Eligible learners enroll directly while seats remain open."""
        service = make_service(capacity=2, eligible=("L1", "L2"))

        r1 = service.enroll("L1")
        r2 = service.enroll("L2")

        assert r1.status is EnrollmentStatus.ENROLLED
        assert r1.learner_id == "L1"
        assert r1.waitlist_position is None
        assert r2.status is EnrollmentStatus.ENROLLED

        snap = service.get_status()
        assert snap.enrolled == ("L1", "L2")
        assert snap.waitlist == ()
        assert snap.open_seats == 0

    def test_enroll_when_full_waitlists_in_fifo_order(self) -> None:
        """Eligible learners join the waitlist in FIFO order with 1-based positions."""
        service = make_service(capacity=1, eligible=("L1", "L2", "L3"))
        assert service.enroll("L1").status is EnrollmentStatus.ENROLLED

        r2 = service.enroll("L2")
        r3 = service.enroll("L3")

        assert r2.status is EnrollmentStatus.WAITLISTED
        assert r2.waitlist_position == 1
        assert r3.status is EnrollmentStatus.WAITLISTED
        assert r3.waitlist_position == 2
        assert service.get_status().waitlist == ("L2", "L3")

    def test_prerequisite_failure_not_waitlisted(self) -> None:
        """Ineligible learners fail upfront and are never added to the waitlist."""
        service = make_service(capacity=1, eligible=("L1",), ineligible=("L2",))

        # Both when seats are open and when full, prerequisite check rejects upfront.
        r_open = service.enroll("L2")
        assert r_open.status is EnrollmentStatus.PREREQUISITE_FAILED
        assert r_open.learner_id == "L2"
        assert service.get_status().open_seats == 1

        assert service.enroll("L1").status is EnrollmentStatus.ENROLLED
        r_full = service.enroll("L2")
        assert r_full.status is EnrollmentStatus.PREREQUISITE_FAILED
        assert service.get_status().waitlist == ()

    def test_no_prerequisite_makes_everyone_eligible(self) -> None:
        """When required_prerequisite is None, learners without records can enroll."""
        service = make_service(capacity=2, prerequisite=None)

        r1 = service.enroll("L1")
        r2 = service.enroll("L2")
        r3 = service.enroll("L3")

        assert r1.status is EnrollmentStatus.ENROLLED
        assert r2.status is EnrollmentStatus.ENROLLED
        assert r3.status is EnrollmentStatus.WAITLISTED
        assert r3.waitlist_position == 1

    def test_duplicate_enroll_enrolled(self) -> None:
        """Re-enrolling an already enrolled learner is a no-op returning ALREADY_ENROLLED."""
        service = make_service(capacity=2, eligible=("L1",))
        assert service.enroll("L1").status is EnrollmentStatus.ENROLLED

        dup = service.enroll("L1")
        assert dup.status is EnrollmentStatus.ALREADY_ENROLLED
        assert dup.learner_id == "L1"
        assert dup.waitlist_position is None
        assert service.get_status().enrolled == ("L1",)

    def test_duplicate_enroll_waitlisted_keeps_position(self) -> None:
        """Re-enrolling a waitlisted learner preserves their exact FIFO position."""
        service = make_service(capacity=1, eligible=("L1", "L2", "L3"))
        service.enroll("L1")
        service.enroll("L2")
        service.enroll("L3")

        dup = service.enroll("L2")
        assert dup.status is EnrollmentStatus.ALREADY_WAITLISTED
        assert dup.learner_id == "L2"
        assert dup.waitlist_position == 1
        assert service.get_status().waitlist == ("L2", "L3")

    @pytest.mark.parametrize(
        ("offering_id", "capacity", "prerequisite"),
        [
            *[pytest.param(bad, 2, "CS-101", id=f"bad-offering-{i}")
              for i, bad in enumerate(INVALID_IDENTIFIERS)],
            *[pytest.param("CS-301", 2, bad, id=f"bad-prereq-{i}")
              for i, bad in enumerate(INVALID_IDENTIFIERS) if bad is not None],
            pytest.param("CS-301", -1, "CS-101", id="negative-capacity"),
            pytest.param("CS-301", True, "CS-101", id="bool-true-capacity"),
            pytest.param("CS-301", False, "CS-101", id="bool-false-capacity"),
            pytest.param("CS-301", 1.5, "CS-101", id="float-capacity"),
            pytest.param("CS-301", "2", "CS-101", id="str-capacity"),
            pytest.param("CS-301", None, "CS-101", id="none-capacity"),
        ],
    )
    def test_offering_init_rejects_invalid_values(
        self,
        offering_id: object,
        capacity: object,
        prerequisite: object,
    ) -> None:
        """Invalid offering_id, prerequisite, or capacity raises ValueError."""
        with pytest.raises(ValueError):
            CourseWaitlistService(offering_id, capacity, prerequisite)  # type: ignore[arg-type]

    @pytest.mark.parametrize("bad_id", INVALID_IDENTIFIERS)
    def test_learner_ops_reject_invalid_ids(self, bad_id: object) -> None:
        """enroll, drop, and set_completed_courses return INVALID_INPUT without mutating."""
        service = make_service(capacity=1, eligible=("L1",))
        service.enroll("L1")
        before = service.get_status()

        for res in (
            service.enroll(bad_id),  # type: ignore[arg-type]
            service.drop(bad_id),  # type: ignore[arg-type]
            service.set_completed_courses(bad_id, ["CS-101"]),  # type: ignore[arg-type]
        ):
            assert res.status is EnrollmentStatus.INVALID_INPUT
            assert res.learner_id is None
            if isinstance(bad_id, str) and bad_id:
                assert bad_id not in res.message

        assert service.get_status() == before

    @pytest.mark.parametrize(
        "bad_courses",
        [
            None,
            123,
            True,
            "CS-101",
            b"CS-101",
            ["CS-101", ""],
            ["CS-101", " CS-102"],
            ["CS-101", "CS-102\n"],
            ["CS-101", 99],
            ["CS-101", None],
        ],
    )
    def test_set_completed_courses_validation(self, bad_courses: object) -> None:
        """Invalid courses inputs and failing generators do not alter stored prerequisites."""
        service = make_service(capacity=1, eligible=("L1",))

        res = service.set_completed_courses("L1", bad_courses)  # type: ignore[arg-type]
        assert res.status is EnrollmentStatus.INVALID_INPUT
        assert res.learner_id is None

        # A generator raising ValueError mid-iteration must leave L1's courses intact.
        def failing_gen() -> Iterable[str]:
            yield "CS-100"
            raise ValueError("boom")

        gen_res = service.set_completed_courses("L1", failing_gen())
        assert gen_res.status is EnrollmentStatus.INVALID_INPUT
        assert gen_res.learner_id is None

        # L1 must still be eligible from initial setup.
        assert service.enroll("L1").status is EnrollmentStatus.ENROLLED

    def test_drop_unknown_learner(self) -> None:
        """Dropping a learner who is neither enrolled nor waitlisted returns NOT_ENROLLED."""
        service = make_service(capacity=1, eligible=("L1",))
        service.enroll("L1")

        res = service.drop("L999")
        assert res.status is EnrollmentStatus.NOT_ENROLLED
        assert res.learner_id == "L999"
        assert service.get_status().enrolled == ("L1",)

    def test_repeated_drop_does_not_double_promote(self) -> None:
        """A second drop for the same learner returns NOT_ENROLLED and promotes nobody."""
        service = make_service(capacity=1, eligible=("L1", "L2", "L3"))
        service.enroll("L1")
        service.enroll("L2")
        service.enroll("L3")

        first = service.drop("L1")
        second = service.drop("L1")

        assert first.status is EnrollmentStatus.DROPPED_AND_PROMOTED
        assert first.promoted_learner_id == "L2"
        assert second.status is EnrollmentStatus.NOT_ENROLLED

        snap = service.get_status()
        assert snap.enrolled == ("L2",)
        assert snap.waitlist == ("L3",)


class TestSystemWorkflowsAndConcurrency:
    """End-to-end promotion workflows, CLI determinism, and concurrency checks."""

    def test_full_lifecycle_fifo_promotion(self) -> None:
        """Promotions occur strictly in FIFO order while preserving remaining queue order."""
        service = make_service(capacity=2, eligible=("L1", "L2", "L3", "L4", "L5"))
        for lid in ("L1", "L2", "L3", "L4", "L5"):
            service.enroll(lid)

        d1 = service.drop("L1")
        assert d1.status is EnrollmentStatus.DROPPED_AND_PROMOTED
        assert d1.promoted_learner_id == "L3"
        assert d1.skipped_learner_ids == ()
        assert service.get_status().waitlist == ("L4", "L5")

        d2 = service.drop("L2")
        assert d2.status is EnrollmentStatus.DROPPED_AND_PROMOTED
        assert d2.promoted_learner_id == "L4"
        assert service.get_status().enrolled == ("L3", "L4")
        assert service.get_status().waitlist == ("L5",)

    def test_single_ineligible_skipped_and_removed(self) -> None:
        """A waitlisted learner who lost eligibility is skipped and removed on promotion."""
        service = make_service(capacity=1, eligible=("L1", "L2", "L3"))
        service.enroll("L1")
        service.enroll("L2")
        service.enroll("L3")

        assert service.set_completed_courses("L2", []).status is EnrollmentStatus.UPDATED

        res = service.drop("L1")
        assert res.status is EnrollmentStatus.DROPPED_AND_PROMOTED
        assert res.promoted_learner_id == "L3"
        assert res.skipped_learner_ids == ("L2",)

        snap = service.get_status()
        assert snap.enrolled == ("L3",)
        assert snap.waitlist == ()

    def test_cascade_of_ineligible_skipped_in_order(self) -> None:
        """Multiple consecutive ineligible head candidates are skipped in queue order."""
        service = make_service(capacity=1, eligible=("L1", "L2", "L3", "L4", "L5"))
        for lid in ("L1", "L2", "L3", "L4", "L5"):
            service.enroll(lid)

        service.set_completed_courses("L2", [])
        service.set_completed_courses("L3", [])

        res = service.drop("L1")
        assert res.status is EnrollmentStatus.DROPPED_AND_PROMOTED
        assert res.promoted_learner_id == "L4"
        assert res.skipped_learner_ids == ("L2", "L3")

        snap = service.get_status()
        assert snap.enrolled == ("L4",)
        assert snap.waitlist == ("L5",)

    def test_all_ineligible_leaves_seat_vacant(self) -> None:
        """When all waitlisted learners fail prerequisites, all are removed and seat stays open."""
        service = make_service(capacity=1, eligible=("L1", "L2", "L3"))
        service.enroll("L1")
        service.enroll("L2")
        service.enroll("L3")

        service.set_completed_courses("L2", [])
        service.set_completed_courses("L3", [])

        res = service.drop("L1")
        assert res.status is EnrollmentStatus.DROPPED
        assert res.promoted_learner_id is None
        assert res.skipped_learner_ids == ("L2", "L3")

        snap = service.get_status()
        assert snap.enrolled == ()
        assert snap.waitlist == ()
        assert snap.open_seats == 1
        service.verify_invariants()

    def test_enroll_fills_vacant_seat_after_exhaustion(self) -> None:
        """After all-ineligible exhaustion leaves a seat open, a new enroll takes it directly."""
        service = make_service(capacity=1, eligible=("L1", "L2", "L4"))
        service.enroll("L1")
        service.enroll("L2")
        service.set_completed_courses("L2", [])

        drop_res = service.drop("L1")
        assert drop_res.status is EnrollmentStatus.DROPPED
        assert drop_res.skipped_learner_ids == ("L2",)

        next_res = service.enroll("L4")
        assert next_res.status is EnrollmentStatus.ENROLLED
        assert service.get_status().enrolled == ("L4",)
        assert service.get_status().waitlist == ()

    def test_waitlist_self_drop_no_promotion(self) -> None:
        """Dropping from the waitlist removes only that learner without freeing a seat."""
        service = make_service(capacity=1, eligible=("L1", "L2", "L3"))
        service.enroll("L1")
        service.enroll("L2")
        service.enroll("L3")

        res = service.drop("L2")
        assert res.status is EnrollmentStatus.DROPPED_FROM_WAITLIST
        assert res.promoted_learner_id is None
        assert res.skipped_learner_ids == ()

        snap = service.get_status()
        assert snap.enrolled == ("L1",)
        assert snap.waitlist == ("L3",)

    def test_reenroll_after_drop_joins_back_of_queue(self) -> None:
        """A learner who drops and re-enrolls joins the tail of a full waitlist."""
        service = make_service(capacity=1, eligible=("L1", "L2", "L3"))
        service.enroll("L1")
        service.enroll("L2")
        service.enroll("L3")

        assert service.drop("L2").status is EnrollmentStatus.DROPPED_FROM_WAITLIST
        re_res = service.enroll("L2")
        assert re_res.status is EnrollmentStatus.WAITLISTED
        assert re_res.waitlist_position == 2
        assert service.get_status().waitlist == ("L3", "L2")

    def test_demo_cli_output_and_exit_code(self) -> None:
        """CLI --demo exits 0 and emits the exact milestone lines in order."""
        proc = subprocess.run(
            [sys.executable, "cli.py", "--demo"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0
        assert tuple(proc.stdout.splitlines()) == EXPECTED_DEMO_LINES

    def test_demo_output_independent_of_hash_seed(self) -> None:
        """CLI --demo output is byte-for-byte identical across PYTHONHASHSEED values."""
        outputs: list[str] = []
        for seed in ("0", "123"):
            env = os.environ.copy()
            env["PYTHONHASHSEED"] = seed
            proc = subprocess.run(
                [sys.executable, "cli.py", "--demo"],
                cwd=REPO_ROOT,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            assert proc.returncode == 0
            outputs.append(proc.stdout)

        assert outputs[0] == outputs[1]

    def test_concurrent_enroll_and_drop_preserve_invariants(self) -> None:
        """Coordinated concurrent enroll() and drop() calls preserve all offering invariants."""
        capacity = 3
        learners = tuple(f"L{i}" for i in range(1, 11))
        service = make_service(capacity=capacity, eligible=learners)

        # Pre-seed 2 enrolled learners so drop workers contend with enrolling workers.
        assert service.enroll("L1").status is EnrollmentStatus.ENROLLED
        assert service.enroll("L2").status is EnrollmentStatus.ENROLLED

        actions: list[tuple[str, str]] = [
            ("enroll", "L3"),
            ("enroll", "L4"),
            ("enroll", "L5"),
            ("enroll", "L6"),
            ("enroll", "L7"),
            ("enroll", "L8"),
            ("drop", "L1"),
            ("drop", "L2"),
            ("drop", "L4"),
            ("enroll", "L9"),
            ("enroll", "L10"),
        ]
        barrier = Barrier(len(actions))
        errors: list[BaseException] = []

        def worker(op: str, learner_id: str) -> None:
            try:
                barrier.wait(timeout=5)
                if op == "enroll":
                    service.enroll(learner_id)
                else:
                    service.drop(learner_id)
            except BaseException as exc:  # pragma: no cover - captured for assertion
                errors.append(exc)

        threads = [Thread(target=worker, args=action) for action in actions]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=5)

        assert not errors
        snapshot = service.get_status()
        assert 0 <= len(snapshot.enrolled) <= capacity
        assert set(snapshot.enrolled).isdisjoint(snapshot.waitlist)
        assert len(snapshot.enrolled) == len(set(snapshot.enrolled))
        assert len(snapshot.waitlist) == len(set(snapshot.waitlist))
        service.verify_invariants()


class TestRegressionInvariants:
    """Regression coverage for edge cases, immutability, and invariant enforcement."""

    def test_zero_capacity_waitlists_eligible_learners(self) -> None:
        """Capacity 0 waitlists eligible learners; unknown and waitlist drops never open seats."""
        service = make_service(capacity=0, eligible=("L1", "L2"))

        r1 = service.enroll("L1")
        r2 = service.enroll("L2")
        assert r1.status is EnrollmentStatus.WAITLISTED
        assert r1.waitlist_position == 1
        assert r2.status is EnrollmentStatus.WAITLISTED
        assert r2.waitlist_position == 2

        assert service.drop("L999").status is EnrollmentStatus.NOT_ENROLLED
        assert service.drop("L1").status is EnrollmentStatus.DROPPED_FROM_WAITLIST

        snap = service.get_status()
        assert snap.enrolled == ()
        assert snap.waitlist == ("L2",)
        assert snap.open_seats == 0
        service.verify_invariants()

    def test_drop_with_empty_waitlist_frees_seat(self) -> None:
        """Dropping when the waitlist is empty frees the seat with empty skipped_learner_ids."""
        service = make_service(capacity=1, eligible=("L1",))
        service.enroll("L1")

        res = service.drop("L1")
        assert res.status is EnrollmentStatus.DROPPED
        assert res.promoted_learner_id is None
        assert res.skipped_learner_ids == ()

        snap = service.get_status()
        assert snap.enrolled == ()
        assert snap.open_seats == 1
        service.verify_invariants()

    def test_invariants_hold_after_invalid_operations(self) -> None:
        """A battery of negative and invalid operations leaves all invariants intact."""
        service = make_service(capacity=2, eligible=("L1", "L2", "L3"), ineligible=("L4",))
        service.enroll("L1")
        service.enroll("L2")
        service.enroll("L3")

        service.enroll("L4")
        service.enroll("L1")
        service.enroll("L3")
        service.enroll("")
        service.enroll(None)  # type: ignore[arg-type]
        service.drop("L999")
        service.drop("\n")
        service.set_completed_courses("L3", "CS-101")  # type: ignore[arg-type]
        service.set_completed_courses("bad\t", ["CS-101"])

        service.verify_invariants()
        snap = service.get_status()
        assert snap.enrolled == ("L1", "L2")
        assert snap.waitlist == ("L3",)

    def test_verify_invariants_detects_corruption(self) -> None:
        """verify_invariants() raises InvariantError when internal state is corrupted."""
        # 1. Enrolled count exceeds capacity.
        over_cap = make_service(capacity=1, eligible=("L1", "L2"))
        over_cap._enrolled["L1"] = None
        over_cap._enrolled["L2"] = None
        with pytest.raises(InvariantError):
            over_cap.verify_invariants()

        # 2. Disjointness violation (learner in both enrolled and waitlist).
        overlap = make_service(capacity=1, eligible=("L1",))
        overlap._enrolled["L1"] = None
        overlap._waitlist.append("L1")
        with pytest.raises(InvariantError):
            overlap.verify_invariants()

        # 3. Duplicate entries inside waitlist.
        dup_wait = make_service(capacity=1, eligible=("L1", "L2"))
        dup_wait._enrolled["L1"] = None
        dup_wait._waitlist.extend(["L2", "L2"])
        with pytest.raises(InvariantError):
            dup_wait.verify_invariants()

        # 4. Open seat coexisting with non-empty waitlist.
        open_with_wait = make_service(capacity=2, eligible=("L1", "L2"))
        open_with_wait._enrolled["L1"] = None
        open_with_wait._waitlist.append("L2")
        with pytest.raises(InvariantError):
            open_with_wait.verify_invariants()

    def test_snapshot_and_results_are_immutable(self) -> None:
        """OperationResult and OfferingSnapshot are frozen and expose tuples, not mutables."""
        service = make_service(capacity=1, eligible=("L1", "L2"))
        res = service.enroll("L1")
        service.enroll("L2")
        snap = service.get_status()

        assert isinstance(snap.enrolled, tuple)
        assert isinstance(snap.waitlist, tuple)
        assert isinstance(res.skipped_learner_ids, tuple)

        with pytest.raises(FrozenInstanceError):
            res.learner_id = "L999"  # type: ignore[misc]
        with pytest.raises(FrozenInstanceError):
            snap.capacity = 99  # type: ignore[misc]

    def test_set_completed_courses_does_not_alias_caller_data(self) -> None:
        """Mutating the caller's course collection after set_completed_courses has no effect."""
        courses = ["CS-101"]
        service = make_service(capacity=1)
        assert service.set_completed_courses("L1", courses).status is EnrollmentStatus.UPDATED

        courses.clear()
        assert service.enroll("L1").status is EnrollmentStatus.ENROLLED
