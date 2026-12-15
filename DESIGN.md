# Course Waitlist Service — Design Specification

> **Slice:** Bounded single-offering Course Waitlist Service in Python 3.11+ (stdlib runtime + `pytest`), in-memory thread-safe store, and deterministic 10-step `--demo` CLI walkthrough.

---

## 1. Scope & Requirement Traceability Matrix

No starter kit or existing codebase was supplied for this assessment; therefore, starter-kit concurrency preservation is conditional and does not apply. In its place, this design introduces proportionate single-process concurrency hardening via a per-offering `threading.RLock()`.

### Tier 1 — Assessment Requirements

| Criterion / Requirement | Assessment Expectation | Design Element |
| --- | --- | --- |
| **AC1** | Enrollment succeeds when capacity remains and the prerequisite is satisfied. | `CourseWaitlistService.enroll(learner_id)` checks `_is_eligible(learner_id)` and `len(_enrolled) < capacity`, inserts into `_enrolled`, and returns `EnrollmentStatus.ENROLLED`. |
| **AC2** | Full offering routes eligible learners to FIFO waitlist once only; duplicate safety. | `enroll(learner_id)` checks `_enrolled` (`ALREADY_ENROLLED`) and `_waitlist` (`ALREADY_WAITLISTED` with 1-based `waitlist_position`, preserving queue spot) before appending to `_waitlist` (`WAITLISTED`). |
| **AC3** | Dropping an enrolled learner opens a seat and promotes the earliest eligible waitlisted learner. | `drop(learner_id)` scans `_waitlist` head-first, removes the dropping learner and promotes the first eligible candidate into `_enrolled`, returning `DROPPED_AND_PROMOTED`. |
| **AC4** | Ineligible learners are never enrolled or promoted; `SKIP-AND-REMOVE` applied consistently (including all-ineligible exhaustion). | `enroll()` returns `PREREQUISITE_FAILED` without waitlisting; `drop()` skips and removes ineligible head candidates into `skipped_learner_ids`, returning `DROPPED` with a vacant seat if none are eligible. |
| **AC5** | Invalid requests and duplicate drops return clear results without corrupting state. | Shared identifier/iterable validation returns `INVALID_INPUT` (`learner_id=None`, fixed non-echoing message); unknown or repeated drops return `NOT_ENROLLED` with no state mutation. |
| **AC6** | Focused automated tests covering capacity, duplicates, FIFO, prerequisites, invalid/repeated drops, and concurrency. | Planned 3-tier `pytest` suite (`TestUnitEnrollmentAndDrops`, `TestSystemWorkflowsAndConcurrency`, `TestRegressionInvariants`) derived from acceptance criteria and invariants, including a `threading.Barrier` contention test. |
| **AC7** | Candid AI usage recorded with prompts, dispositions, and verification evidence. | Governance artifacts (`AGENTS.md`, `MASTER_PROMPT.md`, `PLANNING_FLOWCHARTS.md`, `AI_PROMPT_RECORD.md`) with human-authored dispositions and scrubbed execution logs. |

*Candidate expectations also satisfied by this design:* explicit assumptions documented below, zero secrets or PII in code/docs/logs, and a complete self-contained runnable slice.

### Tier 2 — Engineering Hardening Implemented

* **Cascade `SKIP-AND-REMOVE` promotion:** Scans consecutively across any number of ineligible head candidates in a single atomic drop operation and records them in queue order in `skipped_learner_ids`.
* **All-ineligible waitlist exhaustion outcome:** Removes all scanned ineligible candidates, leaves the freed seat vacant, populates `skipped_learner_ids`, and returns `DROPPED` rather than silently promoting an ineligible learner.
* **Waitlist self-drop without false promotion:** `drop()` for a waitlisted learner removes only that learner from `_waitlist` and returns `DROPPED_FROM_WAITLIST` without altering `_enrolled` or triggering promotion.
* **Re-enrollment at the back of the queue:** A learner who drops (from enrolled or waitlist) and later re-enrolls follows standard `enroll()` rules and joins the tail of `_waitlist` when full.
* **Shared identifier & iterable validation (`AGENTS.md` 3.1):** Single validation helper enforcing `str`, `1..64` length, no leading/trailing whitespace, and `isprintable()`, plus atomic single-pass `courses` consumption in `set_completed_courses`.
* **Defensive frozen snapshots:** `OperationResult` and `OfferingSnapshot` are `@dataclass(frozen=True)` types backed by `tuple` collections so callers cannot mutate internal state.
* **Per-offering `threading.RLock()` atomic state transitions:** Wraps the full check-and-update sequence across `enroll`, `drop`, `set_completed_courses`, `get_status`, and `verify_invariants`, using plan-then-apply in `drop()`.
* **Focused concurrency test:** One deterministic `threading.Barrier` test verifying post-contention invariants under concurrent `enroll()` and `drop()` calls.
* **Post-operation invariant verification:** `verify_invariants()` explicitly checks all four domain invariants and raises `InvariantError` (never `assert`, which `python -O` strips).
* **Deterministic 10-step CLI `--demo`:** Thin `cli.py` running a self-contained, byte-for-byte deterministic walkthrough on `CS-301`.

### Tier 3 — Deferred Edge Cases & Enterprise Evolution (Documented Only)

* **Administrative zero-capacity hold workflows:** Excluded because `capacity == 0` is already handled uniformly as a waitlist-only offering without adding administrative hold states or lifecycle controls.
* **Persistent storage:** Excluded because an in-memory store satisfies the single-offering slice without database, migration, or ORM complexity.
* **Multi-instance concurrency & DB locking (`SKIP LOCKED`):** Excluded because horizontal scaling requires external coordination (e.g., PostgreSQL row locks) outside a single-process Python prototype.
* **Idempotency keys & transactional outbox:** Excluded because there is no HTTP/network retry boundary or external event bus in this in-process service.
* **AuthN/AuthZ & audit logs:** Excluded because identity, RBAC, and compliance persistence belong to an API/platform perimeter rather than core domain logic.
* **Offer-expiration TTL:** Excluded because immediate synchronous promotion avoids background timers, seat-hold states, and clock-driven expiration races.

---

## 2. Key Assumptions & Tradeoffs

### Language & Runtime Stack Rationale

* **Python 3.11+ standard library + `pytest` (test-only):** Chosen because no starter kit or stack constraint was supplied, and the Python 3.11+ stdlib (`collections.deque`, `dataclasses`, `enum`, `argparse`, `threading`, `typing`) directly provides $O(1)$ FIFO queue primitives, immutable value types, re-entrant locking, and CLI argument parsing with **zero runtime dependencies** and minimal setup overhead.

### Domain & Operational Assumptions

* **Single offering per service instance:** Each `CourseWaitlistService` manages one `offering_id` with a fixed `capacity` (`int`, not `bool`, `>= 0`). `capacity == 0` is valid and routes all eligible learners to the waitlist.
* **Single optional prerequisite:** `required_prerequisite` is either a single course code (`str`) or `None` (`None` means every learner is eligible).
* **Dynamic eligibility at two checkpoints only:** Eligibility is evaluated at `enroll()` and at promotion inside `drop()`. A learner who is already `ENROLLED` and subsequently loses a prerequisite in `completed_courses` is **not** removed or revoked.
* **Permanent loss of position without notification:** A learner skipped during `SKIP-AND-REMOVE` promotion loses their waitlist position permanently and receives no out-of-band notification; once eligible again, they must re-enroll and join the back of the queue.
* **Unbounded waitlist:** `capacity` bounds `enrolled` only; the waitlist has no maximum length cap.
* **Single-process execution:** All state resides in process memory and is protected by an in-process lock; multi-process deployment is out of scope.

### Tradeoff: `SKIP-AND-REMOVE` vs. `skip-and-retain`

* **Choice:** `SKIP-AND-REMOVE` permanently removes ineligible candidates encountered at the head of `_waitlist` during seat promotion and records them in `OperationResult.skipped_learner_ids`.
* **Why over `skip-and-retain`:** Leaving ineligible learners in `_waitlist` allows stale entries to clog the front of the queue indefinitely, forces every future `drop()` to re-scan the same ineligible prefix, and lets an ineligible learner preserve queue priority over eligible learners who joined earlier in good standing.
* **Accepted cost:** If a learner's prerequisite was temporarily revoked at the moment a seat opened, they lose their queue spot permanently and must re-enroll at the back once eligible again.

---

## 3. Service Boundary, Architecture & API Design

### Module Separation

* **Domain Core (`course_waitlist/models.py`, `course_waitlist/service.py`, re-exported via `course_waitlist/__init__.py`):** Pure in-process domain state and business rules with **zero I/O** (no `print`, file, network, or environment reads). `CourseWaitlistService` owns its `threading.RLock()` and never exposes mutable internal collections.
* **Thin CLI Layer (`cli.py`):** Uses `argparse` to provide `--demo`, executing a fixed 10-step scenario against `CourseWaitlistService` and writing deterministic line output; printing usage and exiting `0` when called with no arguments.

### Public API (`CourseWaitlistService`)

| Member / Method | Signature | Return Type | Notes |
| --- | --- | --- | --- |
| Constructor | `CourseWaitlistService(offering_id: str, capacity: int, required_prerequisite: str | None = None)` | `CourseWaitlistService` | Validates inputs; raises `ValueError` on invalid IDs, invalid prerequisite, or non-int/bool/negative capacity. |
| Properties | `offering_id`, `capacity`, `required_prerequisite` | `str`, `int`, `str | None` | Read-only configuration properties. |
| `enroll` | `enroll(self, learner_id: str) -> OperationResult` | `OperationResult` | Validates ID, prevents duplicates, checks prerequisite, enrolls or appends to FIFO waitlist. |
| `drop` | `drop(self, learner_id: str) -> OperationResult` | `OperationResult` | Validates ID; handles waitlist self-drop, unknown/repeated drop, or enrolled drop + cascade promotion. |
| `set_completed_courses` | `set_completed_courses(self, learner_id: str, courses: Iterable[str]) -> OperationResult` | `OperationResult` | Atomically validates `learner_id` and all `courses`, then replaces `_completed[learner_id]`. |
| `get_status` | `get_status(self) -> OfferingSnapshot` | `OfferingSnapshot` | Returns frozen snapshot (`offering_id`, `capacity`, `required_prerequisite`, `enrolled`, `waitlist`, `open_seats`). |
| `verify_invariants` | `verify_invariants(self) -> None` | `None` | Acquires lock and checks all 4 domain invariants; raises `InvariantError` on any violation. |

### `EnrollmentStatus` & `OperationResult` Contract

Every state-changing learner call returns a frozen `OperationResult(status, learner_id, message, promoted_learner_id=None, skipped_learner_ids=(), waitlist_position=None)`.

| `EnrollmentStatus` | When Returned | State Mutates? | Populated `OperationResult` Fields (`learner_id`, optional fields) |
| --- | --- | --- | --- |
| `ENROLLED` | Valid, eligible learner enrolled with open capacity. | Yes (`_enrolled`) | `learner_id=<id>`; `promoted_learner_id=None`, `skipped_learner_ids=()`, `waitlist_position=None`. |
| `WAITLISTED` | Valid, eligible learner appended to waitlist when full (`len(_enrolled) == capacity`). | Yes (`_waitlist`) | `learner_id=<id>`, `waitlist_position=<1-based int>`; others default (`None` / `()`). |
| `ALREADY_ENROLLED` | `enroll()` called for a learner already in `_enrolled`. | No | `learner_id=<id>`; optional fields default (`None` / `()`). |
| `ALREADY_WAITLISTED` | `enroll()` called for a learner already in `_waitlist`. | No | `learner_id=<id>`, `waitlist_position=<existing 1-based int>`; others default (`None` / `()`). |
| `PREREQUISITE_FAILED` | `enroll()` called when `required_prerequisite` is not in learner's `_completed`. | No | `learner_id=<id>`; optional fields default (`None` / `()`). |
| `DROPPED` | Enrolled learner dropped and either waitlist was empty or all waitlisted candidates were ineligible. | Yes (`_enrolled`, and `_waitlist` if skipped) | `learner_id=<id>`, `skipped_learner_ids=<tuple of skipped IDs or ()>`; `promoted_learner_id=None`, `waitlist_position=None`. |
| `DROPPED_AND_PROMOTED` | Enrolled learner dropped and an eligible waitlisted learner was promoted into the freed seat. | Yes (`_enrolled`, `_waitlist`) | `learner_id=<id>`, `promoted_learner_id=<promoted id>`, `skipped_learner_ids=<tuple of skipped IDs or ()>`; `waitlist_position=None`. |
| `DROPPED_FROM_WAITLIST` | Waitlisted learner dropped; removed from `_waitlist` without freeing a seat. | Yes (`_waitlist`) | `learner_id=<id>`; optional fields default (`None` / `()`). |
| `NOT_ENROLLED` | `drop()` called for an unknown/never-enrolled learner or a repeated drop. | No | `learner_id=<id>`; optional fields default (`None` / `()`). |
| `INVALID_INPUT` | Invalid `learner_id` (`enroll`, `drop`, `set_completed_courses`) or invalid `courses` (`set_completed_courses`). | No | `learner_id=None`, fixed non-echoing `message` (`"Invalid learner_id."` or `"Invalid courses."`); optional fields default (`None` / `()`). |
| `UPDATED` | `set_completed_courses()` validated and replaced the learner's completed course set. | Yes (`_completed`) | `learner_id=<id>`; optional fields default (`None` / `()`). |

---

## 4. Internals & Data Structure Selection Rationale

| Internal Structure | Type | Operations & Honest Complexity | Rationale |
| --- | --- | --- | --- |
| `_enrolled` | `dict[str, None]` | Membership, insert, delete: $O(1)$ average; snapshot `tuple(_enrolled)`: $O(E)$. | Acts as an insertion-ordered set in Python 3.7+, giving $O(1)$ membership and deterministic roster order across runs (unlike plain `set`, whose iteration order varies with hash seed). |
| `_waitlist` | `collections.deque[str]` | Tail `append` and head `popleft`: $O(1)$; membership test (`in`), `index()` lookup, and self-drop `remove()`: $O(W)$; snapshot `tuple(_waitlist)`: $O(W)$. | Natural FIFO queue with $O(1)$ enqueue/promote pops. Linear $O(W)$ scan for duplicates/self-drop is accepted at single-offering scale to avoid maintaining a parallel `set` and risking a second source of truth. |
| `_completed` | `dict[str, set[str]]` | Learner lookup (`_completed.get(id, frozenset())`) and prerequisite check (`req in ...`): $O(1)$ average; update: $O(M)$ for $M$ courses. | Single authoritative store for prerequisite truth; avoids syncing a separate boolean flag. |
| `_lock` | `threading.RLock` | Lock acquire/release: $O(1)$. | Protects the entire check-and-update sequence across `enroll`, `drop`, `set_completed_courses`, `get_status`, and `verify_invariants` without deadlocking on re-entrant access. |

*Note on complexity notation:* $E = \text{len}(\text{\_enrolled})$, $W = \text{len}(\text{\_waitlist})$, $M = \text{len}(\text{courses})$. Promotion removes $k$ contiguous head items (`skipped` plus optional `promoted`) via $k$ `popleft()` calls in $O(k)$ time.

### Concurrency Boundaries

* Per-offering `threading.RLock()` prevents in-process check-then-act races and torn snapshot reads within a single Python process.
* Multi-process and distributed concurrency are explicitly out of scope for this in-memory prototype.
* Passing multi-threaded barrier tests verify that invariants hold under tested contention schedules; they do not constitute a formal proof of exhaustive race-freedom across arbitrary schedules.

---

## 5. State Machine, Invariants & Prerequisite Promotion Rule

### Domain Invariants (`verify_invariants()`)

Checked under `_lock` and enforced by construction after every operation; violations raise `InvariantError` (never `assert`, which `python -O` strips):

1. **Capacity invariant:** `0 <= len(_enrolled) <= capacity`.
2. **Disjoint membership:** `_enrolled` and `_waitlist` share no learner IDs (`set(_enrolled).isdisjoint(_waitlist)`).
3. **Waitlist uniqueness:** `_waitlist` contains no duplicate learner IDs (`len(_waitlist) == len(set(_waitlist))`).
4. **Seat/queue invariant:** An open seat implies an empty waitlist (`len(_enrolled) < capacity` $\implies$ `len(_waitlist) == 0`).

### Single-Source-of-Truth Prerequisite Evaluation

* Eligibility is computed exclusively by `_is_eligible(learner_id)`: `True` if `required_prerequisite is None`, else `required_prerequisite in _completed.get(learner_id, frozenset())`.
* No parallel `is_eligible` boolean is stored anywhere, so `set_completed_courses()` updates are immediately visible to subsequent `enroll()` and `drop()` promotion checks.

### State Transition Summary

| Current Learner State | Operation & Condition | Next Learner State | Outcome Status |
| --- | --- | --- | --- |
| Any | Invalid `learner_id` (or invalid `courses` in `set_completed_courses`) | Unchanged | `INVALID_INPUT` |
| Any | `set_completed_courses(id, valid_courses)` | Unchanged membership (`_completed[id]` replaced) | `UPDATED` |
| `NONE` | `enroll(id)` — ineligible | `NONE` | `PREREQUISITE_FAILED` |
| `NONE` | `enroll(id)` — eligible, `len(_enrolled) < capacity` | `ENROLLED` | `ENROLLED` |
| `NONE` | `enroll(id)` — eligible, `len(_enrolled) == capacity` | `WAITLISTED` (tail) | `WAITLISTED` |
| `ENROLLED` | `enroll(id)` | `ENROLLED` | `ALREADY_ENROLLED` |
| `WAITLISTED` | `enroll(id)` | `WAITLISTED` (same position) | `ALREADY_WAITLISTED` |
| `NONE` | `drop(id)` | `NONE` | `NOT_ENROLLED` |
| `WAITLISTED` | `drop(id)` | `NONE` | `DROPPED_FROM_WAITLIST` |
| `ENROLLED` | `drop(id)` — eligible waitlisted candidate found | `NONE` (promoted head moves `WAITLISTED` $\to$ `ENROLLED`; skipped move `WAITLISTED` $\to$ `NONE`) | `DROPPED_AND_PROMOTED` |
| `ENROLLED` | `drop(id)` — waitlist empty or all waitlisted ineligible | `NONE` (any scanned waitlisted move `WAITLISTED` $\to$ `NONE`; seat open) | `DROPPED` |

### `SKIP-AND-REMOVE` & Plan-Then-Apply Promotion

When an enrolled learner drops, `drop()` executes in two phases under `_lock`:

1. **Plan (read-only scan):** Iterate `_waitlist` head-first, appending ineligible learners to `skipped` until the first eligible learner (`promoted`) is found, or the queue ends (`promoted = None`). No state is mutated during scanning.
2. **Apply (atomic update):** Delete the dropping learner from `_enrolled`, `popleft()` the contiguous scanned prefix (`len(skipped) + (1 if promoted else 0)`) from `_waitlist`, and add `promoted` to `_enrolled` if present. If `promoted is None`, the newly freed seat stays open and `DROPPED` is returned with `skipped_learner_ids=tuple(skipped)`.

### `enroll(learner_id)` Decision & State Flow

```mermaid
flowchart TD
    Start([Start: enroll learner_id]) --> ValidID{Valid learner_id identifier?}
    ValidID -->|No| ErrInput([Return INVALID_INPUT<br/>No State Mutation])
    ValidID -->|Yes| Lock[Acquire Per-Offering RLock]

    Lock --> IsEnrolled{Already in<br/>ENROLLED?}
    IsEnrolled -->|Yes| Rel1[Release Lock] --> RetEnrolled([Return ALREADY_ENROLLED])

    IsEnrolled -->|No| IsWaitlisted{Already in<br/>WAITLIST?}
    IsWaitlisted -->|Yes| Rel2[Release Lock] --> RetWaitlisted([Return ALREADY_WAITLISTED<br/>Keep FIFO Position, Report It])

    IsWaitlisted -->|No| HasPrereq{Eligible?}
    HasPrereq -->|No| Rel3[Release Lock] --> RetPrereq([Return PREREQUISITE_FAILED<br/>Do Not Waitlist])

    HasPrereq -->|Yes| HasCap{"len(enrolled) < capacity?"}
    HasCap -->|Yes| AddEnrolled[Add to ENROLLED] --> Rel4[Release Lock] --> RetSuccess([Return ENROLLED])
    HasCap -->|No| AddWaitlist[Append to WAITLIST Deque] --> Rel5[Release Lock] --> RetQueued([Return WAITLISTED + 1-based Position])
```

### `drop(learner_id)` & Cascade `SKIP-AND-REMOVE` FIFO Promotion

```mermaid
flowchart TD
    Start([Start: drop learner_id]) --> ValidID{Valid learner_id identifier?}
    ValidID -->|No| ErrInput([Return INVALID_INPUT<br/>No State Mutation])
    ValidID -->|Yes| Lock[Acquire Per-Offering RLock]

    Lock --> InWaitlist{Learner in<br/>WAITLIST?}
    InWaitlist -->|Yes| RemWait[Remove from WAITLIST<br/>No Seat Freed] --> Rel1[Release Lock] --> RetWaitDrop([Return DROPPED_FROM_WAITLIST])

    InWaitlist -->|No| InEnrolled{Learner in<br/>ENROLLED?}
    InEnrolled -->|No| Rel2[Release Lock] --> RetNotEnrolled([Return NOT_ENROLLED])

    InEnrolled -->|Yes| Scan["PLAN (no mutation yet): scan WAITLIST head-first<br/>collect ineligible candidates ahead of first eligible one"]
    Scan --> Found{First eligible<br/>candidate found?}

    Found -->|Yes| ApplyP["APPLY together: remove learner from ENROLLED,<br/>remove skipped + promoted from WAITLIST,<br/>add promoted to ENROLLED"]
    ApplyP --> Rel4[Release Lock] --> RetPromoted([Return DROPPED_AND_PROMOTED<br/>promoted_learner_id + skipped_learner_ids])

    Found -->|No| ApplyD["APPLY together: remove learner from ENROLLED,<br/>remove all scanned candidates from WAITLIST<br/>seat stays vacant"]
    ApplyD --> Rel3[Release Lock] --> RetDropOnly([Return DROPPED<br/>skipped_learner_ids empty if waitlist was empty])
```

---

## 6. Validation & Hygiene

All identifiers (`offering_id`, non-`None` `required_prerequisite`, `learner_id`, and course codes) pass through one shared validator enforcing `isinstance(v, str)`, `1 <= len(v) <= 64`, `v == v.strip()`, and `v.isprintable()`, which rejects `\r`, `\n`, `\t`, ANSI escapes (`\x1b`), and Unicode line separators (`\u2028`) without raising on non-string inputs. In `set_completed_courses()`, `courses` rejects `None`, `str`, `bytes`, and non-iterables, consumes the iterable once into a `list` inside `try ... except (TypeError, ValueError):`, and validates every item before replacing `_completed[learner_id]`, guaranteeing that failing generators or invalid items never partially mutate state. Every `INVALID_INPUT` response returns `learner_id=None` and a fixed non-echoing message (`"Invalid learner_id."` or `"Invalid courses."`), all read/result objects are frozen dataclasses wrapping immutable tuples so callers cannot alias internal collections, and the entire runtime relies solely on the Python 3.11+ standard library.

---

## 7. Limitations & Follow-up Risks

* **In-memory volatility:** All enrollment, waitlist, and completed-course state disappears when the Python process terminates.
* **Single-process locking & concurrency test limits:** `threading.RLock()` serializes threads within one process only; multi-process callers would race without an external store, and `pytest` thread tests only demonstrate invariant preservation under tested contention rather than proving exhaustive race-freedom.
* **Static prerequisite state:** Completed-course updates are push-based via `set_completed_courses()`, and already-enrolled learners are not retroactively dropped if their prerequisite is later cleared.
* **No notification of skipped learners:** Candidates removed via `SKIP-AND-REMOVE` lose their queue position silently with no event or notification delivery.
* **No offer TTL or waitlist cap:** Promotions apply immediately rather than holding seats for an acceptance window, and an unbounded waitlist means `O(W)` queue scans grow linearly if a single offering accumulates a very large waitlist.
