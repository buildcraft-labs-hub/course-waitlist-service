"""CLI entrypoint for the deterministic 10-step course waitlist walkthrough.

Usage:
    python cli.py --demo    Run the deterministic 10-step CS-301 waitlist walkthrough.
    python cli.py           Print usage summary and exit 0.

Output:
    Line-oriented, deterministic state and operation summary with no timestamps or set
    printing; returns exit code 0 on success and 2 on unrecognized CLI flags.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable

from course_waitlist import CourseWaitlistService, OfferingSnapshot, OperationResult


def _format_ids(ids: tuple[str, ...]) -> str:
    return f"[{', '.join(ids)}]"


def _format_result(call: str, result: OperationResult) -> str:
    parts = [f"    {call} -> {result.status.value}"]
    if result.waitlist_position is not None:
        parts.append(f"position={result.waitlist_position}")
    if result.promoted_learner_id is not None:
        parts.append(f"promoted={result.promoted_learner_id}")
    if result.skipped_learner_ids:
        parts.append(f"skipped={_format_ids(result.skipped_learner_ids)}")
    return " | ".join(parts)


def _format_state(snapshot: OfferingSnapshot, label: str = "state") -> str:
    enrolled = _format_ids(snapshot.enrolled)
    waitlist = _format_ids(snapshot.waitlist)
    return (
        f"    {label}: enrolled={enrolled} waitlist={waitlist} "
        f"seats={len(snapshot.enrolled)}/{snapshot.capacity}"
    )


def run_demo(write: Callable[[str], None] = print) -> None:
    """Execute the deterministic 10-step CS-301 scenario and emit formatted lines."""
    write("=== Course Waitlist Demo: CS-301 (capacity=2, prerequisite=CS-101) ===")

    # ── Step 1: Initialize offering and record completed courses
    write("[1] Initialize offering and record completed courses")
    service = CourseWaitlistService(
        offering_id="CS-301",
        capacity=2,
        required_prerequisite="CS-101",
    )
    for learner_id in ("L1", "L2", "L4", "L5", "L6"):
        res = service.set_completed_courses(learner_id, ["CS-101"])
        write(_format_result(f"set_completed_courses({learner_id})", res))
        if learner_id == "L2":
            # Keep L3 in sequential L1..L6 output order right after L2.
            res_l3 = service.set_completed_courses("L3", [])
            write(_format_result("set_completed_courses(L3)", res_l3))

    # ── Step 2: Enroll L1 and L2 (seats available)
    write("[2] Enroll L1 and L2 (seats available)")
    for learner_id in ("L1", "L2"):
        write(_format_result(f"enroll({learner_id})", service.enroll(learner_id)))
    write(_format_state(service.get_status()))

    # ── Step 3: Enroll L3 without the prerequisite
    write("[3] Enroll L3 without the prerequisite")
    write(_format_result("enroll(L3)", service.enroll("L3")))
    write(_format_state(service.get_status()))

    # ── Step 4: Enroll L4, L5, L6 while full
    write("[4] Enroll L4, L5, L6 while full")
    for learner_id in ("L4", "L5", "L6"):
        write(_format_result(f"enroll({learner_id})", service.enroll(learner_id)))
    write(_format_state(service.get_status()))

    # ── Step 5: Duplicate enrollment requests
    write("[5] Duplicate enrollment requests")
    write(_format_result("enroll(L1)", service.enroll("L1")))
    write(_format_result("enroll(L4)", service.enroll("L4")))
    write(_format_state(service.get_status()))

    # ── Step 6: L5 drops from the waitlist
    write("[6] L5 drops from the waitlist")
    write(_format_result("drop(L5)", service.drop("L5")))
    write(_format_state(service.get_status()))

    # ── Step 7: L4 loses the prerequisite while waiting
    write("[7] L4 loses the prerequisite while waiting")
    write(_format_result("set_completed_courses(L4)", service.set_completed_courses("L4", [])))
    write(_format_state(service.get_status()))

    # ── Step 8: L1 drops; L4 is skipped and removed, L6 is promoted
    write("[8] L1 drops; L4 is skipped and removed, L6 is promoted")
    write(_format_result("drop(L1)", service.drop("L1")))
    write(_format_state(service.get_status()))

    # ── Step 9: Repeated and unknown drops
    write("[9] Repeated and unknown drops")
    write(_format_result("drop(L1)", service.drop("L1")))
    write(_format_result("drop(L999)", service.drop("L999")))
    write(_format_state(service.get_status()))

    # ── Step 10: Verify invariants
    write("[10] Verify invariants")
    service.verify_invariants()
    write("    verify_invariants() -> OK")
    write(_format_state(service.get_status(), label="final state"))
    write("=== Demo complete ===")


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser for the course waitlist demo entrypoint."""
    parser = argparse.ArgumentParser(
        description="Course Waitlist Service CLI (single-offering deterministic demo).",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        default=False,
        help="Run the deterministic 10-step CS-301 waitlist walkthrough.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Parse CLI arguments, run --demo if requested, or print usage and exit 0."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.demo:
        run_demo(write=print)
        return 0
    parser.print_usage()
    return 0


if __name__ == "__main__":
    sys.exit(main())
