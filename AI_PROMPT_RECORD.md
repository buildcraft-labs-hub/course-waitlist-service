# AI Prompt and Use Record

> **Governance Rule:** This record documents both pre-implementation AI-assisted planning (Part 1 / Checkpoint 0) and gated code/test/doc generation in Google Antigravity (Part 2 / Checkpoints 1–4). All review dispositions (`ACCEPTED`, `EDITED`, `REJECTED`), rationales, and verification outcomes are authored and verified exclusively by the human engineer. No credentials, tokens, local paths, usernames, or PII are included in this record.

## Layered Agentic Rule Architecture

To prevent context bloat and separate domain invariants from language-level code hygiene, AI generation in this repository is governed by a two-tier rule setup:

* **Workspace Contract (`AGENTS.md` / `GEMINI.md`):** Enforces single-offering scope boundaries, state invariants, `SKIP-AND-REMOVE` promotion semantics, `threading.RLock()` atomicity, and deterministic CLI output.
* **Glob-Scoped Style Rule (`.agents/rules/python-style.md`, triggered on `**/*.py`):** Automatically injects Python-specific hygiene rules during code generation—requiring design-note docstrings (explaining edge cases rather than restating method names), `# ──` logical step dividers, strict type annotations, `@dataclass(frozen=True)` value objects, and zero-I/O separation inside `course_waitlist/`.

---

## Part 1: Pre-Implementation Decomposition & Prompt Architecture (Checkpoint 0)

**AI Assistant Used:** Google Gemini (Planning & Architecture Review)\
**Artifacts Produced:** `AGENTS.md` (and `GEMINI.md`), `MASTER_PROMPT.md`, `PLANNING_FLOWCHARTS.md`

### 1.1 How the Final Prompt & Governance Contract Arrived

1. **Assessment Audit & Language/Scope Framing**

   * **Prompt Focus:** Audited the assessment brief against project requirements before writing any code, verifying workspace state, language rationale, and deliverable expectations.
   * **AI Output Summary:** Confirmed no starter repository or `Course-Registration-Rubric-Score.md` file was supplied, *created by self*. Established Python 3.11+ standard library + `pytest` as the runtime/test stack (zero runtime dependencies, $O(1)$ `deque` queue operations, immutable dataclasses, and clean CLI execution within a 7–8 hour timebox), keeping unrequested infrastructure (web UI, REST API, database, Docker/Kubernetes) out of scope.
   * **Disposition (`ACCEPTED`):** Adopted the Python 3.11+ standard-library design with explicit documentation of why Python was chosen.

2. **Edge-Case Discovery & Policy Locking**

   * **Prompt Focus:** Probed unstated negative scenarios, drop triggers, and which corner cases belonged in runtime code versus design documentation.
   * **AI Output Summary:** Surfaced key edge cases—mid-waitlist prerequisite revocation (`SKIP-AND-REMOVE`), cascade multi-skip promotion, all-ineligible queue exhaustion (leaving the seat vacant and returning `DROPPED` with `skipped_learner_ids`), waitlist self-drop without false promotion, duplicate enrollment/drop idempotency, and input validation.
   * **Disposition (`EDITED`):** Kept core invariant-protecting behaviors in code (Tier 2 hardening) while moving administrative zero-capacity hold workflows, database row locking (`SKIP LOCKED`), RBAC/audit logs, and seat-offer TTL expiration strictly into `DESIGN.md` as documented-only deferred items (Tier 3) to keep the codebase proportionate.

3. **Deterministic CLI & Verification Strategy**

   * **Prompt Focus:** Evaluated how evaluators run and verify a CLI prototype and how to capture reproducible verification evidence.
   * **AI Output Summary:** Proposed a deterministic 10-step `python cli.py --demo` walkthrough exercising all positive and negative paths, paired with scrubbed terminal logs in `artifacts/` and a 3-tier `pytest` suite (`Unit`, `System/Workflow`, `Regression/Invariants`).
   * **Disposition (`EDITED`):** Removed an earlier interactive REPL option from the CLI scope so `cli.py --demo` remains single-purpose, deterministic, and byte-for-byte reproducible regardless of `PYTHONHASHSEED`.

4. **Independent Adversarial Review & Implementation Contract Hardening**

   * **Prompt Focus:** Conducted multiple rounds of independent engineering review of `AGENTS.md`, `MASTER_PROMPT.md`, and `PLANNING_FLOWCHARTS.md` before execution.
   * **Key Edits & Rejections Made (`EDITED` / `REJECTED`):**
     * **Rejected Dual-Source Prerequisite Tracking:** Removed a proposed parallel `is_eligible` boolean flag; enforced a single source of truth via `completed_courses: dict[str, set[str]]` evaluated dynamically at enrollment and promotion time.
     * **Clarified Result Contract & Safe Iterable Handling:** Corrected Section 2.5 so it distinguishes learner-facing state-changing methods (`OperationResult`) from read-only `get_status()` (`OfferingSnapshot`) and `verify_invariants()` (`None` / `InvariantError`), and hardened `set_completed_courses()` to safely return `INVALID_INPUT` on `None`, non-iterables, bare strings/bytes, or iterators raising `(TypeError, ValueError)`.
     * **Right-Sized Concurrency & Verification:** Retained a per-offering `threading.RLock()` across all public operations (`enroll`, `drop`, `set_completed_courses`, `get_status`, `verify_invariants`) and a single deterministic `threading.Barrier` concurrency test on a capacity-3 offering, while rejecting `sys.setswitchinterval(1e-6)` stress loops, manual fault-injection checklists, and artificial Git-identity rituals as disproportionate to the 7–8 hour timebox.
     * **Hardened Promotion Atomicity & Human-Owned Governance:** Specified a `plan-then-apply` promotion scan, insertion-ordered `dict[str, None]` for deterministic roster output, scoped role personas per checkpoint, and human-only authoring of `ACCEPTED`/`EDITED`/`REJECTED` dispositions.

*(Note: Any token figures mentioned during planning—approximately 35K–65K tokens total across checkpoints—were rough planning estimates only and are not reported as measured usage.)* 


---

## Part 2: Gated Antigravity Execution Log (Checkpoints 1–4)

> **Instructions for Antigravity:** Do NOT fabricate or pre-fill dispositions, rationale, or verification outputs below. During Checkpoints 1–3, the human reviewer appends each entry after inspecting diffs and running verification commands. In Checkpoint 4, verify completeness and sanitization only.

---

### Pre-Checkpoint Workspace Inspection (Human)

* **Workspace Check:** `Inspected the workspace before Checkpoint 1 and confirmed no starter repository`
* **Environment Setup:** `Recorded local git init, creation of .gitignore, placement of AGENTS.md and .agents/rules/python-style.md, and .venv setup with Python 3.14.4 (>= 3.11) and pytest==9.2.0 (pip install -r requirements.txt).`

---

### Checkpoint 1: Design Specification (`DESIGN.md`)

* **Tool / Mode:** Gemini 4 hydrogen Antigravity (Manual Review Mode — Auto-Proceed Disabled)
* **Exact Prompt Used:** 
> Follow all rules and scope boundaries defined in AGENTS.md / GEMINI.md.
No starter kit was provided; we are building a bounded single-offering Course Waitlist Service in Python 3.11+ (stdlib runtime + pytest) with an in-memory thread-safe store and a CLI whose single feature is the deterministic 10-step --demo walkthrough.
Do NOT add a frontend, HTTP API, database, multi-course catalog, interactive REPL, Docker/Kubernetes setup, or external runtime dependencies.
Do NOT write dispositions (ACCEPTED/EDITED/REJECTED) or verification evidence in AI_PROMPT_RECORD.md; the human reviewer does that.
> PERSONA: Act as a pragmatic Principal Backend & Platform Engineer specializing in bounded domain modeling, state invariants, and single-process concurrency. Prioritize clarity, simplicity, and strict scope discipline over enterprise abstractions.
TASK — CHECKPOINT 1 ONLY (Create ONLY `DESIGN.md`; do NOT generate `course_waitlist/` code, CLI code, or tests yet):
Create `DESIGN.md` for this bounded course-waitlist service. Keep it crisp, proportionate to the single-offering scope, and structured with these exact sections:

> 1.Scope & Requirement Traceability Matrix:
>   - Tier 1 (Assessment Requirements): Core enrollment and drop functionality for one offering, capacity enforcement, FIFO waitlist management and promotion, prerequisite validation, duplicate enrollment prevention, safe handling of invalid and repeated drops, focused automated tests, design documentation, and candid AI usage & verification evidence. Map each of the 7 acceptance criteria in the assessment to a design element. (Clarify that starter-kit concurrency preservation is conditional and no starter kit was supplied.)

* **AI Response Summary:**

  > Summary of DESIGN.md
Scope & Requirement Traceability Matrix:
Tier 1: Maps AC1–AC7 to design elements and clarifies that no starter kit was supplied, so starter-kit concurrency preservation is conditional and replaced by per-offering threading.RLock() hardening.
Tier 2: Covers cascade SKIP-AND-REMOVE, all-ineligible exhaustion (DROPPED + skipped_learner_ids + vacant seat), waitlist self-drop, re-enrollment at the back, shared identifier & iterable validation, defensive frozen snapshots, RLock() atomicity, focused threading.Barrier test, verify_invariants(), and deterministic 10-step --demo.
Tier 3: Six concise one-line bullets documenting deferred items (zero-capacity hold workflows, persistent storage, multi-instance DB locking/SKIP LOCKED, idempotency keys/outbox, AuthN/AuthZ & audit logs, offer-expiration TTL).
Key Assumptions & Tradeoffs: Python 3.11+ stdlib + pytest rationale, single-offering/prerequisite/single-process assumptions, capacity == 0 handling, and SKIP-AND-REMOVE vs. skip-and-retain.
Service Boundary, Architecture & API Design: Separation of zero-I/O course_waitlist/ core from cli.py, public API table for CourseWaitlistService, and complete 11-status EnrollmentStatus / OperationResult contract table.
Internals & Data Structure Selection Rationale: Honest complexities for _enrolled (dict[str, None]), _waitlist (collections.deque[str]), _completed (dict[str, set[str]]), and _lock (threading.RLock()), plus explicit single-process concurrency boundaries.
State Machine, Invariants & Prerequisite Promotion Rule: Four invariants checked by verify_invariants() (InvariantError), single-source-of-truth _completed evaluation, state transition table, plan-then-apply promotion, and Flowcharts 2 and 3 from PLANNING_FLOWCHARTS.md.
Validation & Hygiene: Single shared printable-only identifier rule, atomic single-pass courses consumption, fixed non-echoing INVALID_INPUT messages, frozen snapshots, and zero-dependency stdlib runtime.
Limitations & Follow-up Risks: In-memory volatility, single-process lock/test boundaries, static prerequisites, no notification for skipped learners, no offer TTL, and unbounded waitlist scan scaling.
Pausing here for your review and approval before moving to Checkpoint 2.
* **Human Review Disposition & Rationale (`ACCEPTED` / `EDITED` / `REJECTED`):** ACCEPTED
* **Files Affected:** `DESIGN.md`
* **Verification Performed:** `Done, Confirmed alignments and Mermaid diagrams`

---

### Checkpoint 2: Core Models, Thread-Safe Service & CLI (`course_waitlist/`, `cli.py`)

* **Tool / Mode:** Google Antigravity (Manual Review Mode — Auto-Proceed Disabled)
* **Exact Prompt Used:**
  > going with Checkpoint 2 now:

Follow all rules and scope boundaries defined in AGENTS.md / GEMINI.md.
No starter kit was provided; we are building a bounded single-offering Course Waitlist Service in Python 3.11+ (stdlib runtime + pytest) with an in-memory thread-safe store and a CLI whose single feature is the deterministic 10-step --demo walkthrough.
Do NOT add a frontend, HTTP API, database, multi-course catalog, interactive REPL, Docker/Kubernetes setup, or external runtime dependencies.
Do NOT write dispositions (ACCEPTED/EDITED/REJECTED) or verification evidence in AI_PROMPT_RECORD.md; the human reviewer does that.

PERSONA: Act as a Senior Python Backend Engineer writing clean, idiomatic Python 3.11+ standard-library code. Focus on atomic state transitions, defensive encapsulation, and zero external runtime dependencies.

TASK — CHECKPOINT 2 ONLY (Read `DESIGN.md` and AGENTS.md section 5 "Implementation Contract" first; section 5 is authoritative for signatures, algorithms, messages and the exact demo output; do NOT write tests or README yet):
Implement the core runtime package and CLI:

1. `requirements.txt`: Include only `pytest>=8` (minimum pin). Also create `.gitignore` (`.venv/`, `__pycache__/`, `.pytest_cache/`, `.coverage`).
2. `course_waitlist/__init__.py` and `course_waitlist/models.py`:
   - `EnrollmentStatus` enum (`ENROLLED`, `WAITLISTED`, `ALREADY_ENROLLED`, `ALREADY_WAITLISTED`, `PREREQUISITE_FAILED`, `DROPPED`, `DROPPED_AND_PROMOTED`, `DROPPED_FROM_WAITLIST`, `NOT_ENROLLED`, `INVALID_INPUT`, `UPDATED`).
   - Frozen `OperationResult` dataclass: `status`, `learner_id: str | None`, `message`, `promoted_learner_id: str | None = None`, `skipped_learner_ids: tuple[str, ...] = ()`, `waitlist_position: int | None = None` (1-based; set for `WAITLISTED` and `ALREADY_WAITLISTED`).
   - Frozen `OfferingSnapshot` dataclass with tuples: enrolled roster (insertion order), ordered waitlist, capacity, open seats.
   - One shared identifier validation helper implementing the rule in AGENTS.md 3.1 (str, non-empty, <= 64, no leading/trailing whitespace, not whitespace-only, `isprintable()`), reused for offering_id, learner_id and course codes. Offering init raises `ValueError`; capacity must be `int` (not `bool`) `>= 0`.
3. `course_waitlist/service.py`:
   - `CourseWaitlistService(offering_id, capacity, required_prerequisite: str | None = None)` managing one offering. `None` prerequisite means everyone is eligible.
   - Single-source-of-truth prerequisite representation: `completed_courses: dict[str, set[str]]` updated via `set_completed_courses(learner_id, courses: Iterable[str]) -> OperationResult` (`UPDATED` or `INVALID_INPUT`). Validate `learner_id`, reject `None` / `str` / `bytes` / non-iterables, consume `courses` once into a list inside `try ... except (TypeError, ValueError):` returning `INVALID_INPUT` without mutating state if iteration or course-code validation fails. Eligibility is a pure function evaluated at both enrollment and promotion time (no boolean eligibility flag anywhere).
   - Protect `enroll()`, `drop()`, `set_completed_courses()`, `get_status()`, and `verify_invariants()` with a per-offering `threading.RLock()` covering the complete check-and-update sequence:
     - `enroll(learner_id)`: validate, duplicates (`ALREADY_ENROLLED`, `ALREADY_WAITLISTED` with position), prerequisite (`PREREQUISITE_FAILED`, not waitlisted), then enroll or append to FIFO waitlist (`WAITLISTED` with position).
     - `drop(learner_id)`: validate, waitlist self-drop (`DROPPED_FROM_WAITLIST`), unknown/repeated (`NOT_ENROLLED`), or enrolled drop with `SKIP-AND-REMOVE` cascade FIFO promotion returning `DROPPED_AND_PROMOTED` (with `promoted_learner_id` and any `skipped_learner_ids`) or `DROPPED` (seat left vacant; `skipped_learner_ids` populated if candidates were skipped).
     - Promotion must be implemented as: scan the queue head-first to find the first eligible candidate and the list of ineligible candidates ahead of it, THEN apply all mutations together (remove skipped, remove promoted from queue, add to enrolled). Eligibility lookup uses `completed_courses.get(learner_id, frozenset())`. Every `INVALID_INPUT` result has `learner_id=None` and a fixed message.
     - `get_status()` returning a frozen `OfferingSnapshot`.
     - `verify_invariants()` that RAISES an explicit `InvariantError` (do not use `assert`, which `python -O` strips) when: `len(enrolled) > capacity`, enrolled/waitlist not disjoint, duplicates in waitlist, or an open seat coexists with a non-empty waitlist.
4. `cli.py` (argparse):
   - `python cli.py --demo` runs a deterministic, readable, self-contained 10-step scenario on `CS-301` (capacity 2, prerequisite `CS-101`); with no args print usage and exit 0. No REPL.
     1. Initialize `CS-301` (`capacity=2`, `prereq="CS-101"`), then call `set_completed_courses` for `L1`, `L2`, `L4`, `L5`, `L6` with `["CS-101"]` and for `L3` with `[]`.
     2. Enroll `L1` and `L2` -> `ENROLLED` (2/2).
     3. Reject `L3` (missing `CS-101`) -> `PREREQUISITE_FAILED` (not waitlisted).
     4. Enroll `L4`, `L5`, `L6` -> FIFO waitlist `[#1 L4, #2 L5, #3 L6]`.
     5. Duplicate enroll `L1` (`ALREADY_ENROLLED`) and `L4` (`ALREADY_WAITLISTED`, still `#1`).
     6. `L5` drops from waitlist -> `DROPPED_FROM_WAITLIST`; queue `[#1 L4, #2 L6]`, seats 2/2.
     7. `set_completed_courses("L4", [])` while waiting -> `L4` loses eligibility.
     8. `L1` drops -> `L4` skipped and removed; `L6` promoted (`DROPPED_AND_PROMOTED`, skipped `[L4]`, seats 2/2).
     9. Duplicate drop `L1` and unknown drop `L999` -> both `NOT_ENROLLED` (state untouched).
     10. Run `verify_invariants()` and print the final snapshot (enrolled `[L2, L6]`, waitlist empty).
   - Output must be byte-for-byte deterministic across runs (no sets printed, no timestamps).

Pause after creating these files so I can inspect the locking, single-source-of-truth prerequisite model, edge-case handling, and CLI output.

* **AI Response Summary:**

  > Implemented Checkpoint 2 only (no tests, README.md, or AI_PROMPT_RECORD.md edits):

Created Files
requirements.txt: pytest>=8 only.
.gitignore: .venv/, __pycache__/, .pytest_cache/, .coverage.
course_waitlist/__init__.py: Re-exports CourseWaitlistService, EnrollmentStatus, InvariantError, OfferingSnapshot, and OperationResult.
course_waitlist/models.py:
MAX_ID_LENGTH = 64, is_valid_identifier(), and require_identifier() (enforcing str, 1..64 length, trimmed, and isprintable(), without echoing invalid input).
11-member EnrollmentStatus enum, InvariantError, and frozen OperationResult and OfferingSnapshot dataclasses (with open_seats property).
course_waitlist/service.py:
CourseWaitlistService with read-only properties, threading.RLock() around all state mutations and inspections, dict[str, None] for _enrolled, collections.deque[str] for _waitlist, and dict[str, set[str]] for _completed (no boolean eligibility flag).
Single-pass courses consumption in set_completed_courses() rejecting None/str/bytes/bytearray, non-iterables, failing iterables, and invalid course codes without mutating state.
Plan-then-apply SKIP-AND-REMOVE cascade promotion in drop(), returning DROPPED_AND_PROMOTED or DROPPED (with skipped_learner_ids), and explicit InvariantError checks in verify_invariants().
cli.py: argparse entrypoint running the deterministic 10-step CS-301 walkthrough on --demo, printing usage with exit code 0 when called with no args, and exiting 2 on unknown flags.
Observed Checks
python3 cli.py --demo: exited 0 with all 41 lines matching AGENTS.md.
PYTHONHASHSEED=0 vs. PYTHONHASHSEED=123 subprocess comparison: exited 0 with identical stdout (41 lines).
python3 cli.py: printed usage and exited 0; python3 cli.py --unknown: exited 2.

Pausing here for your review before moving to Checkpoint 3.

* **Human Review Disposition & Rationale (`ACCEPTED` / `EDITED` / `REJECTED`):**
  * `ACCEPTED`
* **Files Affected:** `requirements.txt`, `.gitignore`, `course_waitlist/__init__.py`, `course_waitlist/models.py`, `course_waitlist/service.py`, `cli.py`
* **Verification Performed:** (If identical (expected): diff prints nothing and exits with code 0 (echo $? prints 0).)
If different: diff shows a unified line-by-line diff of exactly where the output drifted.

`/course-waitlist-service$ diff -u <(PYTHONHASHSEED=0 python3 cli.py --demo) <(PYTHONHASHSEED=123 python3 cli.py --demo)
/course-waitlist-service$ 
/course-waitlist-service$ diff -u <(PYTHONHASHSEED=0 python3 cli.py --demo) <(PYTHONHASHSEED=1234 python3 cli.py --demo)`

---

### Checkpoint 3: Focused 3-Tier Test Suite & Empirical Verification (`tests/test_waitlist.py`)

* **Tool / Mode:** Google Antigravity (Manual Review Mode — Auto-Proceed Disabled)
* **Exact Prompt Used:**

  > Checkpoint3: 
Follow all rules and scope boundaries defined in AGENTS.md.
No starter kit was provided; we are building a bounded single-offering Course Waitlist Service in Python 3.11+ (stdlib runtime + pytest) with an in-memory thread-safe store and a CLI whose single feature is the deterministic 10-step --demo walkthrough.
Do NOT add a frontend, HTTP API, database, multi-course catalog, interactive REPL, Docker/Kubernetes setup, or external runtime dependencies.
Do NOT write dispositions (ACCEPTED/EDITED/REJECTED) or verification evidence in AI_PROMPT_RECORD.md; the human reviewer does that.

PERSONA: Act as a Staff Software Engineer in Test (SDET) focused on edge-case coverage, negative testing, invariant auditing, and deterministic concurrency verification.

TASK — CHECKPOINT 3 ONLY. Use the test names and helper in AGENTS.md section 5.6. Write tests from the ACCEPTANCE CRITERIA and `DESIGN.md` (status table, invariants, flowcharts), not by mirroring `service.py`; read the service only to learn import paths and method names.
Create a focused, deterministic suite in `tests/__init__.py` and `tests/test_waitlist.py` organized into three explicit test classes:

1. `TestUnitEnrollmentAndDrops`:
   - Available capacity enrollment; full capacity enrollment adds to FIFO waitlist with correct position.
   - Prerequisite failure rejected upfront (`PREREQUISITE_FAILED`, not added to waitlist); `required_prerequisite=None` makes everyone eligible.
   - Duplicate enroll while enrolled (`ALREADY_ENROLLED`) and while waitlisted (`ALREADY_WAITLISTED`, preserves queue position).
   - Offering initialization validation: empty/whitespace ID, ID > 64 chars, ID with `\r`/`\n`/`\t`/ESC, leading/trailing whitespace, non-`str` ID, negative capacity, boolean capacity, non-int capacity, invalid prerequisite all raise `ValueError`.
   - Learner validation: same bad-ID classes return `INVALID_INPUT` (including `None`/`int`) without raising or mutating state; `set_completed_courses` rejects `None`, `int`, bare `str`, invalid course codes, and a generator raising `ValueError` during iteration without replacing the stored set; valid call returns `UPDATED`.
   - Unknown learner drop (`NOT_ENROLLED`) and repeated drop (`NOT_ENROLLED`, no double promotion).
2. `TestSystemWorkflowsAndConcurrency`:
   - Complete enrollment and FIFO promotion lifecycle (earliest eligible promoted, order preserved for the rest).
   - Single and cascade consecutive ineligible learners skipped and removed during promotion, promoting the next eligible learner; `skipped_learner_ids` order matches queue order.
   - All-ineligible exhaustion: all removed and listed in `skipped_learner_ids`, seat remains vacant, status `DROPPED`, then a later `enroll` fills the vacant seat directly.
   - Waitlist self-drop removes only that learner without freeing a seat or promoting.
   - Re-enrollment after drop joins the back of the waitlist when full.
   - CLI `--demo` subprocess test using `sys.executable`, explicit `cwd` of the repo root, asserting exit code 0, expected milestone lines, and identical output across two runs with different `PYTHONHASHSEED`.
   - One deterministic concurrency test (`test_concurrent_enroll_and_drop_preserve_invariants`) using `threading.Barrier` to coordinate concurrent workers against a capacity-3 offering with a controlled mix of `enroll()` and `drop()` operations, asserting:
     - `0 <= len(snapshot.enrolled) <= capacity`
     - `snapshot.enrolled` and `snapshot.waitlist` are disjoint
     - No duplicate learner entries exist in `enrolled` or `waitlist`
     - `verify_invariants()` succeeds without raising `InvariantError`
     - Do not assert a specific final enrollment order unless the test explicitly controls operation order, and do not use `sys.setswitchinterval` or multi-hundred-iteration stress loops.
3. `TestRegressionInvariants`:
   - Zero-capacity offering routes eligible learners directly to the waitlist; drop of an unknown learner is `NOT_ENROLLED`; dropping a waitlisted learner never creates a seat.
   - Drop when waitlist is empty frees the seat cleanly (`DROPPED`, empty `skipped_learner_ids`).
   - Post-failure invariant audit after a battery of negative/invalid operations.
   - `verify_invariants()` itself raises `InvariantError` when internal state is deliberately corrupted in the test (proves the check is real).
   - Defensive snapshot test: frozen dataclass and tuples; mutating anything obtained from `get_status()` or a result cannot alter service state.

After creating the tests, execute `pytest -v` and `python cli.py --demo` and display the actual terminal outputs. Do not fabricate outputs if any test fails.

* **AI Response Summary:**
Created tests/__init__.py and tests/test_waitlist.py with make_service() and all 27 spec-derived tests across TestUnitEnrollmentAndDrops (11), TestSystemWorkflowsAndConcurrency (10, including CLI --demo determinism and a threading.Barrier contention test), and TestRegressionInvariants (6).
Initial python3 cli.py --demo passed (0), while pytest -v failed because pytest and python3.14-venv (ensurepip) were not installed on the host.
Follow-up prompt (installation is done till pip install -r requirements.txt): re-ran verification in .venv — all 78 collected test items passed under default PYTHONHASHSEED, 0, and 123 (78 passed), and .venv/bin/python cli.py --demo exited 0 with deterministic 41-line output.

* **Human Review Disposition & Rationale (`ACCEPTED` / `EDITED` / `REJECTED`):** EDITED
* **Files Affected:** `tests/__init__.py`, `tests/test_waitlist.py`, `artifacts/test_execution.log`, `artifacts/demo_execution.log`
* **Empirical Verification (Human-Executed):**
  * pytest -v result: 78 passed (consistent across default, PYTHONHASHSEED=0, and PYTHONHASHSEED=123), saved to artifacts/test_execution.log.
  * python cli.py --demo result: exit code 0, deterministic 41-line output across PYTHONHASHSEED=0 / 123 / 1234, saved to artifacts/demo_execution.log.

---

### Checkpoint 4: Operational Guide (`README.md`) & Final Record Audit

* **Tool / Mode:** Google Antigravity (Manual Review Mode — Auto-Proceed Disabled)
* **Exact Prompt Used:**

  > Checkpoint 4: Follow all rules and scope boundaries defined in AGENTS.md / GEMINI.md. No starter kit was provided; we are building a bounded single-offering Course Waitlist Service in Python 3.11+ (stdlib runtime + pytest) with an in-memory thread-safe store and a CLI whose single feature is the deterministic 10-step --demo walkthrough. Do NOT add a frontend, HTTP API, database, multi-course catalog, interactive REPL, Docker/Kubernetes setup, or external runtime dependencies. Do NOT write dispositions (ACCEPTED/EDITED/REJECTED) or verification evidence in AI_PROMPT_RECORD.md; the human reviewer does that. PERSONA: Act as a Technical Lead & Engineering Reviewer documenting setup instructions, explicit scope tradeoffs, and an honest, verifiable audit log of AI-assisted engineering decisions. TASK — CHECKPOINT 4 ONLY: (1) Create README.md with summary, runtime spec, setup/run commands, AC1–AC7 checklist, candidate expectations, rubric note, and limitations; (2) audit AI_PROMPT_RECORD.md for Checkpoint 0–4 completeness, missing TODOs, PII/path sanitization, and token-estimate labels.

* **AI Response Summary:**

  > Generated README.md summarizing Tier 1/2/3 scope, Python 3.11+ stdlib-only setup/execution commands, AC1–AC7 traceability table, candidate expectations, rubric note, and limitations.
  >Audited AI_PROMPT_RECORD.md and artifacts/test_execution.log, updated [TODO] placeholders and scrubbed local paths/usernames/hostnames.
  >Follow-up updates: aligned README.md and Course-Registration-Rubric-Score.md after assessment contact confirmed authoring a self-assessment scorecard (fixing snapshot → get_status()), added a Mermaid diagram preview note to README.md, and removed GEMINI.md references across AGENTS.md, DESIGN.md, PLANNING_FLOWCHARTS.md, Course-Registration-Rubric-Score.md, and MASTER_PROMPT.md setup/packaging checklists.

* **Human Review Disposition & Rationale (`ACCEPTED` / `EDITED` / `REJECTED`):** EDITED
  * `Authored Course-Registration-Rubric-Score.md after contact confirmation, added Mermaid extension note in PLANNING_FLOWCHARTS.md, excluded few files via .gitignore, scrubbed paths/usernames`
* **Files Affected:** `README.md`, `AI_PROMPT_RECORD.md`, `Course-Registration-Rubric-Score.md`, `DESIGN.md`, `AGENTS.md`, `PLANNING_FLOWCHARTS.md`, `MASTER_PROMPT.md`, `.gitignore`
* **Final Packaging Verification:** `Kept only requried files and folder.`
* **Antigravity session Tokens Summary:**
  > Checkpoint 0 (Pre-Implementation Planning, External Gemini Session): Not logged by Antigravity; ~35K–65K tokens noted during planning was a rough planning estimate only.
  
  > Checkpoints 1–4 (Antigravity Session Transcript, 40 model calls recorded through Checkpoint 4 step 106):
Uncached input tokens: 807,696
Cached input read tokens: 2,305,128
Output tokens: 56,109
Total billed-context tokens (uncached input + output): 863,805 (3,168,933 including cache reads)