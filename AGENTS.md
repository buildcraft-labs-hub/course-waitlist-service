# Project Guardrails & Engineering Rules (Antigravity Governance)

> **Usage:** Place this file at the repository root as `AGENTS.md` so Antigravity enforces these rules automatically.

## 1. Project Context, Language Rationale & Strict Scope Boundaries

* **Context:** No starter kit or starter repository was provided (verify by inspecting the workspace before Checkpoint 1 and record that inspection in `AI_PROMPT_RECORD.md`). Build a minimal, self-contained in-memory service and CLI prototype in **Python 3.11+**.
* **Why Python 3.11+:** No stack constraint or starter kit was supplied; Python 3.11+ standard library (`collections.deque`, `dataclasses`, `enum`, `argparse`, `threading`, `typing`) provides $O(1)$ FIFO queue operations, immutable snapshots, re-entrant locking, and CLI parsing with **zero runtime dependencies** and minimal build overhead within the 7–8 hour timebox, using `pytest` exclusively for tests.
* **Pending Rubric Note:** The assessment references `Course-Registration-Rubric-Score.md` (an AI-Assisted scorecard to be used for rating evidence). It has not been supplied. Do not create or fabricate a mock rubric. Request it from the assessment contact; if still missing at packaging time, state that in `README.md` (without naming the employer) and provide a clearly labeled self-assessment mapped to the 7 assessment acceptance criteria instead.
* **Bounded Scope:** Implement **only** one course offering's enrollment, drop, and FIFO waitlist-promotion slice.
* **Do NOT add:** a web frontend, HTTP/REST server, external database, ORM, authentication/OAuth system, multi-course catalog, payment flow, Docker/Kubernetes manifests, configurable policy engine, or an interactive REPL.
* **Zero Runtime Dependencies:** Use **Python 3.11+ standard library only** for runtime code. Use `pytest` exclusively for automated tests.
* **Package layout:** runtime code lives in `course_waitlist/`; CLI is `cli.py` at the repo root; tests in `tests/`.

## 2. Locked Domain Invariants & Policies

### 2.1 Capacity & Membership Invariants

* **Capacity Invariant:** `0 <= len(enrolled) <= capacity` must hold after every operation, including failed or invalid calls.
* **Disjoint & Unique Membership:** A `learner_id` may exist in at most one active state per offering (`ENROLLED`, `WAITLISTED`, or neither). Never allow duplicate records (including duplicates inside the waitlist).
* **Seat/Queue Invariant:** If an enrolled seat is open (`len(enrolled) < capacity`), the waitlist must be empty. This holds by construction (learners only join the waitlist when full, and promotion runs until a seat is filled or the queue is exhausted) and is checked by `verify_invariants()` (which raises `InvariantError`; it does not use `assert`).

### 2.2 Single-Source-of-Truth Prerequisite Model (`SKIP-AND-REMOVE`)

* **Authoritative State:** Maintain each learner's completed courses as `completed_courses: set[str]`, updated via `set_completed_courses(learner_id, courses)`. A learner with no recorded courses has an empty set.
* **No prerequisite configured:** If `required_prerequisite is None`, every learner is eligible. If provided, it must be a valid course code (same rules as in 3.1).
* **Dynamic Evaluation:** Calculate eligibility dynamically by checking whether `required_prerequisite` exists in the learner's `completed_courses` set. **Do NOT** maintain a parallel Boolean flag (such as `is_eligible`) alongside `completed_courses`, as the two sources of state could drift out of sync.
* **Consistent Application:**
  1. **On `enroll(learner_id)`:** Check eligibility immediately. If ineligible, reject with `PREREQUISITE_FAILED` and **do not** add the learner to the waitlist.
  2. **On `drop(learner_id)` seat promotion:** Re-evaluate eligibility for the learner at the front of the FIFO waitlist. If ineligible, **skip and remove** them from the waitlist, record their ID in `skipped_learner_ids`, and continue inspecting subsequent candidates.
* **Documented assumptions (must appear in `DESIGN.md`):**
  * Eligibility is only re-checked at enroll and at promotion time. A learner who is already `ENROLLED` and later loses a prerequisite is **not** removed.
  * A skipped-and-removed learner loses their queue position permanently; no notification channel exists in this slice (they must re-enroll and go to the back).
  * The waitlist is unbounded.

### 2.3 All-Ineligible Promotion Outcome

* When an enrolled learner drops and every remaining waitlisted learner is found to be ineligible during promotion:
  * Remove all encountered ineligible candidates from the waitlist.
  * Record all their IDs in `skipped_learner_ids`.
  * Leave the newly opened seat vacant.
  * Return `DROPPED` (not `DROPPED_AND_PROMOTED`), preserving all invariants. Never silently promote an ineligible learner.
* `DROPPED` with an empty `skipped_learner_ids` means the waitlist was simply empty.

### 2.4 Preserved Duplicate, Drop & Re-Enrollment Rules

* Duplicate `enroll()` by an already `ENROLLED` learner returns `ALREADY_ENROLLED` without mutating state.
* Duplicate `enroll()` by an already `WAITLISTED` learner returns `ALREADY_WAITLISTED` (with their current `waitlist_position`) while preserving their exact FIFO queue position.
* `drop()` for a `WAITLISTED` learner removes them from the waitlist without freeing an enrolled seat or triggering promotion (`DROPPED_FROM_WAITLIST`).
* `drop()` for an unknown/never-enrolled learner or duplicate `drop()` returns `NOT_ENROLLED` without mutating state.
* Re-enrollment after dropping follows normal enrollment rules: if the offering is full, the learner joins the **back** of the waitlist rather than recovering an earlier queue position.

### 2.5 Result Contract

* Every learner-facing state-changing operation (`enroll`, `drop`, and `set_completed_courses`) returns a **frozen** `OperationResult` (`status`, `learner_id`, `message`, `promoted_learner_id`, `skipped_learner_ids: tuple[str, ...]`, `waitlist_position`).
* Read-only inspection (`get_status()`) returns a frozen `OfferingSnapshot`, and `verify_invariants()` returns `None` or raises `InvariantError`.
* Learner-facing operations never raise for bad learner input; only offering construction raises `ValueError`.
* `set_completed_courses` returns `OperationResult` with status `UPDATED` on success or `INVALID_INPUT`.
* For **every** `INVALID_INPUT` result, `OperationResult.learner_id` is `None` and the message is a fixed string that never echoes the supplied value. This avoids reflecting hostile input anywhere and needs no sanitization code.
* **Eligibility lookup** must not raise for learners with no record: use `completed_courses.get(learner_id, frozenset())`.

## 3. Input Validation, Concurrency & Defensive Encapsulation

### 3.1 Validation Rules (single shared helper, used everywhere)

* **Identifier rule** (`offering_id`, `learner_id`, and course codes): must be a `str`, non-empty, `<= 64` characters, with **no leading/trailing whitespace**, not whitespace-only, and **printable** (`str.isprintable()` must be true). This rejects `\r`, `\n`, `\t`, ANSI escape (`\x1b`) and Unicode line separators (`\u2028`), defending against log/terminal injection beyond just CR/LF.
* **At Offering Initialization:**
  * `offering_id` follows the identifier rule; `required_prerequisite` is `None` or follows the identifier rule.
  * `capacity` must be an `int` (not `bool`) and `>= 0` (secondary zero-capacity administrative hold policies are documented in `DESIGN.md` rather than treated as a separate workflow).
  * Raise `ValueError` on invalid initialization inputs without external validation frameworks.
* **At Learner Operations (`enroll`, `drop`, `set_completed_courses`):**
  * `learner_id` follows the identifier rule.
  * `courses` for `set_completed_courses` must be a non-`None`, non-`str`, non-`bytes` iterable of strings each following the identifier rule.
  * Validate the **entire** `courses` input before replacing the stored set. If `courses` is `None`, a non-iterable (e.g., `int`, `bool`), a bare `str`/`bytes`, contains any invalid course code, or raises `(TypeError, ValueError)` while consuming a generator/iterator, return `INVALID_INPUT` (`learner_id=None`, `message="Invalid courses."`) without mutating existing state.

### 3.2 Concurrency & State Isolation

* **Proportionate Concurrency Hardening:** Because no starter kit with existing concurrency patterns was provided, use a per-offering `threading.RLock()` as a deliberate single-process in-memory hardening measure. Protect `enroll()`, `drop()` (including waitlist promotion), `set_completed_courses()`, `get_status()`, and `verify_invariants()` so every full check-and-update sequence and state inspection executes atomically. Do not introduce distributed locking or database transactions.
* **Honest Concurrency Scope:** Document explicitly in `DESIGN.md` and `README.md` that single-process locking prevents in-process check-then-act races, while multi-process/distributed concurrency is out of scope, and passing thread tests verify invariants under contention rather than proving exhaustive race-freedom.
* **Defensive Snapshots:** Never expose mutable internal sets, dicts, or deques from `get_status()`; return a frozen dataclass of tuples so callers cannot mutate internal state.
* **Failure atomicity:** Compute decisions before mutating where practical (`plan-then-apply`) so an unexpected exception cannot leave a half-applied promotion.
* **Zero Secrets / PII:** Never include credentials, tokens, local user paths, emails, or real personal names in code, prompts, logs, or documentation. Use synthetic IDs (`L1`–`L6`, `CS-301`).

## 4. Workflow & Empirical Verification Discipline

* Execute strictly in **four gated checkpoints** (after a short Checkpoint 0 planning record), pausing after each for diff review, intentional edits, verification, and **human-authored logging**.
* **The human reviewer writes the disposition (`ACCEPTED`/`EDITED`/`REJECTED`) and rationale in `AI_PROMPT_RECORD.md` immediately after each checkpoint.** The AI must not author or backfill dispositions or verification evidence. Checkpoint 4 only checks completeness and sanitization of the record.
* Never fabricate prompts, test outputs, AI decisions, or execution evidence. Record verification results only after actually running `pytest -v` and `python cli.py --demo` and inspecting their outputs.
* **Tests derive from the spec**, not from reading the implementation: write them from the acceptance criteria and `DESIGN.md`.
* **Repository hygiene:** Use Git normally for local version control (do not alter global Git identity or manufacture artificial Git identities). Add a `.gitignore` (`.venv/`, `__pycache__/`, `.pytest_cache/`, `.coverage`) before committing.
* **Saved logs must be scrubbed** of absolute paths, usernames, hostnames, and emails before being placed in `artifacts/`.
* **Time budget (target 7–8 h total):** CP0 0.5 h, CP1 1.5 h, CP2 2 h, CP3 2.5 h, CP4 1 h, packaging/fresh-dir check 0.5 h.

## 5. Implementation Contract (authoritative for Checkpoints 2 and 3)

### 5.1 Repository Layout

```text
course-waitlist-service/
├── .agents/
│   └── rules/
│       └── python-style.md      # Glob-scoped (**/*.py) Python docstring, typing, and layout rules
├── AGENTS.md
├── DESIGN.md
├── AI_PROMPT_RECORD.md
├── README.md
├── requirements.txt
├── .gitignore
├── cli.py
├── course_waitlist/
│   ├── __init__.py
│   ├── models.py
│   └── service.py
├── tests/
│   └── test_waitlist.py
└── artifacts/
    ├── test_execution.log
    └── demo_execution.log
```

### 5.2 `models.py`

* `MAX_ID_LENGTH = 64`.
* `is_valid_identifier(value: object) -> bool`: the rule in 3.1; never raises for any input type.
* `require_identifier(value: object, field: str) -> str`: returns `value` or raises `ValueError(f"invalid {field}")` (message never echoes the value).
* `class EnrollmentStatus(Enum)`: the 11 members, each with `value == name`.
* `class InvariantError(Exception)`.
* `@dataclass(frozen=True) class OperationResult`: `status: EnrollmentStatus`, `learner_id: str | None`, `message: str`, `promoted_learner_id: str | None = None`, `skipped_learner_ids: tuple[str, ...] = ()`, `waitlist_position: int | None = None`.
* `@dataclass(frozen=True) class OfferingSnapshot`: `offering_id: str`, `capacity: int`, `required_prerequisite: str | None`, `enrolled: tuple[str, ...]` (insertion order), `waitlist: tuple[str, ...]` (FIFO order); property `open_seats -> capacity - len(enrolled)`.

### 5.3 `service.py`: `CourseWaitlistService`

* `__init__(self, offering_id: str, capacity: int, required_prerequisite: str | None = None)`; read-only properties `offering_id`, `capacity`, `required_prerequisite`.
* Private state: `_lock: RLock`, `_enrolled: dict[str, None]`, `_waitlist: deque[str]`, `_completed: dict[str, set[str]]`.
* Private `_is_eligible(learner_id) -> bool` (caller holds lock): `True` if prerequisite is `None`, else `prerequisite in self._completed.get(learner_id, frozenset())`.
* Public: `enroll(learner_id) -> OperationResult`, `drop(learner_id) -> OperationResult`, `set_completed_courses(learner_id, courses) -> OperationResult`, `get_status() -> OfferingSnapshot`, `verify_invariants() -> None`.
* `set_completed_courses` validates `learner_id` first, rejects `None` / `str` / `bytes` / non-iterables, consumes `courses` once into a `list` inside `try ... except (TypeError, ValueError):` returning `INVALID_INPUT` on error, validates every item with `is_valid_identifier`, and only then replaces `self._completed[learner_id] = set(validated_items)`. It never touches `_enrolled` or `_waitlist` and works for any valid `learner_id` regardless of enrollment state.
* `waitlist_position` is 1-based (`index + 1`) and is populated only for `WAITLISTED` and `ALREADY_WAITLISTED`.

**`enroll` algorithm** (under `_lock`): invalid id -> `INVALID_INPUT`; in `_enrolled` -> `ALREADY_ENROLLED`; in `_waitlist` -> `ALREADY_WAITLISTED` (+position); not `_is_eligible` -> `PREREQUISITE_FAILED`; `len(_enrolled) < capacity` -> add, `ENROLLED`; else append to `_waitlist`, `WAITLISTED` (+position).

**`drop` algorithm** (under `_lock`): invalid id -> `INVALID_INPUT`; in `_waitlist` -> remove, `DROPPED_FROM_WAITLIST`; not in `_enrolled` -> `NOT_ENROLLED`; otherwise:

1. *Plan:* iterate `_waitlist` head-first, appending each candidate to `skipped` until `_is_eligible(candidate)` is true; that candidate is `promoted`; if none is eligible, `promoted = None` and `skipped` holds the entire queue.
2. *Apply:* delete the dropping learner from `_enrolled`; remove every learner in `skipped` (and `promoted`, if any) from the head of `_waitlist` (they are always a contiguous prefix, so `popleft` that many times); if `promoted`, add it to `_enrolled`.
3. Return `DROPPED_AND_PROMOTED` (`promoted_learner_id=promoted`, `skipped_learner_ids=tuple(skipped)`) or `DROPPED` (`skipped_learner_ids=tuple(skipped)`).

**`verify_invariants`** (under `_lock`) raises `InvariantError` with a short message for: `len(_enrolled) > capacity`; enrolled/waitlist overlap; duplicates in `_waitlist`; `len(_enrolled) < capacity and _waitlist`.

### 5.4 Fixed Messages

Messages are informational only; **tests assert `status` and fields, not message text** (except the demo output in 5.5). Learner IDs in messages are safe because they have passed validation.

| Status | message |
| --- | --- |
| `ENROLLED` | `"{id} enrolled."` |
| `WAITLISTED` | `"{id} waitlisted at position {n}."` |
| `ALREADY_ENROLLED` | `"{id} is already enrolled."` |
| `ALREADY_WAITLISTED` | `"{id} is already waitlisted at position {n}."` |
| `PREREQUISITE_FAILED` | `"{id} has not completed {prerequisite}."` |
| `DROPPED` | `"{id} dropped; seat left open."` |
| `DROPPED_AND_PROMOTED` | `"{id} dropped; {promoted} promoted."` |
| `DROPPED_FROM_WAITLIST` | `"{id} removed from waitlist."` |
| `NOT_ENROLLED` | `"{id} is not enrolled or waitlisted."` |
| `UPDATED` | `"Completed courses recorded for {id}."` |
| `INVALID_INPUT` | `"Invalid learner_id."` or `"Invalid courses."` (fixed) |

### 5.5 `cli.py` and Exact `--demo` Output

* `main(argv: list[str] | None = None) -> int` using `argparse`; `--demo` runs `run_demo(write=print)` and returns 0; no arguments prints usage and returns 0; an unknown argument makes argparse exit 2. Guard with `if __name__ == "__main__": sys.exit(main())`.
* `run_demo(write)` builds its own service; no globals, no randomness, no timestamps, no set printing.
* State line format: `enrolled=[L1, L2] waitlist=[L4, L5, L6] seats=2/2` (`seats = enrolled/capacity`; empty list prints `[]`).
* Result line format: `    {call} -> {STATUS}` plus optional ` | position=N`, ` | promoted=ID`, ` | skipped=[IDs]` (in that order, only when populated).

Expected output (the demo subprocess test asserts these lines in order):

```
=== Course Waitlist Demo: CS-301 (capacity=2, prerequisite=CS-101) ===
[1] Initialize offering and record completed courses
    set_completed_courses(L1) -> UPDATED
    set_completed_courses(L2) -> UPDATED
    set_completed_courses(L3) -> UPDATED
    set_completed_courses(L4) -> UPDATED
    set_completed_courses(L5) -> UPDATED
    set_completed_courses(L6) -> UPDATED
[2] Enroll L1 and L2 (seats available)
    enroll(L1) -> ENROLLED
    enroll(L2) -> ENROLLED
    state: enrolled=[L1, L2] waitlist=[] seats=2/2
[3] Enroll L3 without the prerequisite
    enroll(L3) -> PREREQUISITE_FAILED
    state: enrolled=[L1, L2] waitlist=[] seats=2/2
[4] Enroll L4, L5, L6 while full
    enroll(L4) -> WAITLISTED | position=1
    enroll(L5) -> WAITLISTED | position=2
    enroll(L6) -> WAITLISTED | position=3
    state: enrolled=[L1, L2] waitlist=[L4, L5, L6] seats=2/2
[5] Duplicate enrollment requests
    enroll(L1) -> ALREADY_ENROLLED
    enroll(L4) -> ALREADY_WAITLISTED | position=1
    state: enrolled=[L1, L2] waitlist=[L4, L5, L6] seats=2/2
[6] L5 drops from the waitlist
    drop(L5) -> DROPPED_FROM_WAITLIST
    state: enrolled=[L1, L2] waitlist=[L4, L6] seats=2/2
[7] L4 loses the prerequisite while waiting
    set_completed_courses(L4) -> UPDATED
    state: enrolled=[L1, L2] waitlist=[L4, L6] seats=2/2
[8] L1 drops; L4 is skipped and removed, L6 is promoted
    drop(L1) -> DROPPED_AND_PROMOTED | promoted=L6 | skipped=[L4]
    state: enrolled=[L2, L6] waitlist=[] seats=2/2
[9] Repeated and unknown drops
    drop(L1) -> NOT_ENROLLED
    drop(L999) -> NOT_ENROLLED
    state: enrolled=[L2, L6] waitlist=[] seats=2/2
[10] Verify invariants
    verify_invariants() -> OK
    final state: enrolled=[L2, L6] waitlist=[] seats=2/2
=== Demo complete ===
```

(Step 1 calls `set_completed_courses` with `["CS-101"]` for L1, L2, L4, L5, L6 and `[]` for L3. Step 7 calls it with `[]` for L4.)

### 5.6 Test Inventory (`tests/test_waitlist.py`)

Shared helper `make_service(capacity=2, prerequisite="CS-101", eligible=(...), ineligible=(...))` builds a service and records completed courses. Required test names (parametrize the validation cases):

* `TestUnitEnrollmentAndDrops`: `test_enroll_with_capacity_succeeds`, `test_enroll_when_full_waitlists_in_fifo_order`, `test_prerequisite_failure_not_waitlisted`, `test_no_prerequisite_makes_everyone_eligible`, `test_duplicate_enroll_enrolled`, `test_duplicate_enroll_waitlisted_keeps_position`, `test_offering_init_rejects_invalid_values`, `test_learner_ops_reject_invalid_ids`, `test_set_completed_courses_validation`, `test_drop_unknown_learner`, `test_repeated_drop_does_not_double_promote`
* `TestSystemWorkflowsAndConcurrency`: `test_full_lifecycle_fifo_promotion`, `test_single_ineligible_skipped_and_removed`, `test_cascade_of_ineligible_skipped_in_order`, `test_all_ineligible_leaves_seat_vacant`, `test_enroll_fills_vacant_seat_after_exhaustion`, `test_waitlist_self_drop_no_promotion`, `test_reenroll_after_drop_joins_back_of_queue`, `test_demo_cli_output_and_exit_code`, `test_demo_output_independent_of_hash_seed`, `test_concurrent_enroll_and_drop_preserve_invariants`
* `TestRegressionInvariants`: `test_zero_capacity_waitlists_eligible_learners`, `test_drop_with_empty_waitlist_frees_seat`, `test_invariants_hold_after_invalid_operations`, `test_verify_invariants_detects_corruption`, `test_snapshot_and_results_are_immutable`, `test_set_completed_courses_does_not_alias_caller_data`

Test-only helpers may touch private attributes solely in `test_verify_invariants_detects_corruption`.