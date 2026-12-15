# Course Waitlist Service

A bounded, thread-safe, in-memory **Course Waitlist Service** and deterministic CLI walkthrough for a single course offering, built with Python 3.11+ standard library only (`pytest` for automated tests).

---

## Summary of Scope & Design

No starter repository was supplied for this assessment. Following [DESIGN.md](DESIGN.md) and [AGENTS.md](AGENTS.md), the implementation delivers a self-contained single-offering enrollment, drop, and FIFO waitlist-promotion slice without adding an HTTP server, web UI, database, multi-course catalog, interactive REPL, or container manifests:

* **Tier 1 (Assessment Requirements):** Enrollment up to capacity, FIFO waitlist ordering, single-prerequisite validation, duplicate enrollment protection, seat release with earliest-eligible FIFO promotion, safe handling of invalid/unknown/repeated drops, focused 3-tier automated tests, design documentation, and a candid AI usage record.
* **Tier 2 (Engineering Hardening):** Cascade `SKIP-AND-REMOVE` prerequisite enforcement during promotion, all-ineligible waitlist exhaustion (`DROPPED` with `skipped_learner_ids` and vacant seat), waitlist self-drop (`DROPPED_FROM_WAITLIST`), re-enrollment at the back of the queue, shared printable-only identifier and atomic iterable validation, frozen `OperationResult` / `OfferingSnapshot` types, per-offering `threading.RLock()` atomicity with plan-then-apply drops, explicit `verify_invariants()` (`InvariantError`), a `threading.Barrier` concurrency test, and a deterministic 10-step `--demo` CLI.
* **Tier 3 (Deferred Only in [DESIGN.md](DESIGN.md)):** Administrative zero-capacity hold workflows, persistent storage, multi-instance DB locking (`SKIP LOCKED`), idempotency keys/outbox, AuthN/AuthZ & audit logs, and offer-expiration TTL.

---

## System & Runtime Specification

* **Runtime:** Python 3.11+ (standard library only — **zero external runtime dependencies**).
* **Testing:** `pytest>=8` (`requirements.txt`).
* **Package Layout:**
  * `course_waitlist/models.py` — `EnrollmentStatus`, `OperationResult`, `OfferingSnapshot`, `InvariantError`, `is_valid_identifier`, `require_identifier`.
  * `course_waitlist/service.py` — `CourseWaitlistService` (thread-safe in-memory domain core, zero I/O).
  * `course_waitlist/__init__.py` — public re-exports.
  * `cli.py` — thin `argparse` entrypoint implementing `--demo`.
  * `tests/test_waitlist.py` — 3-tier `pytest` suite (`TestUnitEnrollmentAndDrops`, `TestSystemWorkflowsAndConcurrency`, `TestRegressionInvariants`).

> **Viewing Diagrams:** [DESIGN.md](DESIGN.md) and [PLANNING_FLOWCHARTS.md](PLANNING_FLOWCHARTS.md) include Mermaid flowcharts. They render natively on GitHub; for local Markdown preview in VS Code or Antigravity, install [Markdown Preview Mermaid Support](https://open-vsx.org/vscode/item?itemName=bierner.markdown-mermaid) (`bierner.markdown-mermaid`).

---

## Setup & Execution

Run from the repository root:

```bash
python3 --version          # must be >= 3.11
python3 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python cli.py --demo
pytest -v
```

*(Running `python cli.py` with no flags prints usage and exits `0`; unknown flags exit `2`.)*

---

## Rubric Note & Self-Assessment

`Course-Registration-Rubric-Score.md` was referenced by the assessment but not supplied; after checking with the assessment contact, a self-assessment scorecard was created at [Course-Registration-Rubric-Score.md](Course-Registration-Rubric-Score.md) alongside the acceptance-criteria checklist below.

### Acceptance-Criteria Checklist (Self-Assessment)

| Criterion | Code Mapping | Named Tests (`tests/test_waitlist.py`) | Status |
| --- | --- | --- | --- |
| **AC1.** Enrollment when capacity remains and the prerequisite is satisfied. | `CourseWaitlistService.enroll()`, `_is_eligible()`, `EnrollmentStatus.ENROLLED` (`course_waitlist/service.py`, `models.py`) | `test_enroll_with_capacity_succeeds`, `test_no_prerequisite_makes_everyone_eligible` | Met |
| **AC2.** Waitlisting when full (once only); duplicate safety. | `CourseWaitlistService.enroll()` (`WAITLISTED`, `ALREADY_ENROLLED`, `ALREADY_WAITLISTED`) | `test_enroll_when_full_waitlists_in_fifo_order`, `test_duplicate_enroll_enrolled`, `test_duplicate_enroll_waitlisted_keeps_position` | Met |
| **AC3.** Drop opens a seat and promotes the earliest eligible waitlisted learner. | `CourseWaitlistService.drop()` plan-then-apply promotion (`DROPPED_AND_PROMOTED`), `cli.py` (`run_demo`) | `test_full_lifecycle_fifo_promotion`, `test_waitlist_self_drop_no_promotion`, `test_reenroll_after_drop_joins_back_of_queue`, `test_drop_with_empty_waitlist_frees_seat` | Met |
| **AC4.** Ineligible learner is never enrolled or promoted; `SKIP-AND-REMOVE` applied consistently (including all-ineligible exhaustion). | `enroll()` (`PREREQUISITE_FAILED`), `drop()` cascade `SKIP-AND-REMOVE` (`DROPPED_AND_PROMOTED`, `DROPPED` + `skipped_learner_ids`), `set_completed_courses()` | `test_prerequisite_failure_not_waitlisted`, `test_single_ineligible_skipped_and_removed`, `test_cascade_of_ineligible_skipped_in_order`, `test_all_ineligible_leaves_seat_vacant`, `test_enroll_fills_vacant_seat_after_exhaustion` | Met |
| **AC5.** Invalid requests and duplicate drops return clear results without corrupting state. | `is_valid_identifier()`, `require_identifier()`, `set_completed_courses()` (`INVALID_INPUT`), `drop()` (`NOT_ENROLLED`), `verify_invariants()`, frozen `OfferingSnapshot` / `OperationResult` | `test_offering_init_rejects_invalid_values`, `test_learner_ops_reject_invalid_ids`, `test_set_completed_courses_validation`, `test_drop_unknown_learner`, `test_repeated_drop_does_not_double_promote`, `test_invariants_hold_after_invalid_operations`, `test_verify_invariants_detects_corruption`, `test_snapshot_and_results_are_immutable`, `test_set_completed_courses_does_not_alias_caller_data`, `test_zero_capacity_waitlists_eligible_learners` | Met |
| **AC6.** Focused automated tests (capacity available/full, duplicates, FIFO, prerequisite failure, invalid/repeated drops, concurrency). | `tests/test_waitlist.py` (`TestUnitEnrollmentAndDrops`, `TestSystemWorkflowsAndConcurrency`, `TestRegressionInvariants`), `CourseWaitlistService._lock` (`RLock`) | All 27 test methods (78 parametrized/concrete cases) including `test_concurrent_enroll_and_drop_preserve_invariants`, `test_demo_cli_output_and_exit_code`, `test_demo_output_independent_of_hash_seed` | Met |
| **AC7.** AI use recorded with prompts, dispositions, and verification. | `AGENTS.md`, `MASTER_PROMPT.md`, `PLANNING_FLOWCHARTS.md`, `AI_PROMPT_RECORD.md`, `artifacts/` | Verified via human-reviewed checkpoints and deterministic CLI/test checks | Met |

### Candidate Expectations

* **Stated assumptions:** Documented explicitly in [DESIGN.md](DESIGN.md) (single offering, single optional prerequisite, enrollment/promotion-only eligibility checks, permanent position loss without notification, unbounded waitlist, `capacity == 0` allowed, single-process execution).
* **AI use with independent verification:** Prompts, outputs, and human-authored dispositions are tracked in the AI prompt record alongside empirical `pytest -v` and `cli.py --demo` verification.
* **No secrets/PII in prompts or docs:** Synthetic IDs (`L1`–`L6`, `CS-301`, `CS-101`) only; sanitization audit performed prior to packaging.
* **Complete, runnable submission:** Self-contained package, CLI demo, tests, and scrubbed verification logs under `artifacts/`.

---

## Limitations & Follow-Up Risks

* **In-memory volatility:** All state is stored in memory and lost on process exit.
* **Single-process locking & contention test scope:** `threading.RLock()` serializes threads within one process only; multi-process callers would race without an external store, and the `threading.Barrier` test checks invariants under tested contention rather than proving exhaustive race-freedom.
* **Static prerequisite state:** Completed courses must be pushed via `set_completed_courses()`, and already-enrolled learners are not revoked if prerequisites are later removed.
* **No notification of skipped learners:** Candidates removed by `SKIP-AND-REMOVE` lose their queue position silently.
* **No offer expiration (TTL):** Promotions take effect immediately without a timed seat-hold or acceptance workflow.
* **Unbounded waitlist:** Waitlist length is uncapped, and membership/self-drop operations scan the `deque` in $O(W)$ time.
