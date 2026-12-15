# Master Prompt for Google Antigravity (Gated Execution: Checkpoint 0 + 4 Checkpoints)

> **How to Use This Master Prompt:**
>
> 1. Confirm the workspace directory (`course-waitlist-service/`) has no uninspected starter files (record what you found), then place `AGENTS.md` at the project root. Add `.gitignore`, and use Git normally for local version control (do not alter global Git identity or manufacture artificial identities). In the same message where you ask the assessment contact for `Course-Registration-Rubric-Score.md`, also confirm that no starter project exists.
> 2. Disable Antigravity's auto-proceed ("Always Proceed") mode so every file creation/edit pauses for manual diff review.
> 3. **Checkpoint 0 (human, \~30 min):** start `AI_PROMPT_RECORD.md` yourself. Record that `AGENTS.md`, this Master Prompt, and `PLANNING_FLOWCHARTS.md` were AI-assisted planning artifacts (which tool, what you asked, what you changed after reviewing them). This is real AI use and must be in the record.
> 4. Run **Checkpoint 1** first in a fresh Antigravity thread. Review, edit/refine if needed, verify, and then **you** append the exact prompt, response summary, disposition, and rationale to `AI_PROMPT_RECORD.md`. Repeat for each checkpoint.
> 5. Open a fresh thread for each subsequent checkpoint (referencing `AGENTS.md` and `DESIGN.md`) to keep context lean (rough planning estimate: \~35K–65K tokens total across all checkpoints; do not report this estimate as measured usage).
> 6. Expect to find real issues in the AI output and log them. A record where every item is `ACCEPTED` is weak evidence of independent review. Do not manufacture rejections, but do review adversarially (checklists are given per checkpoint).
> 7. Time budget (target 7–8 h): CP0 0.5 h, CP1 1.5 h, CP2 2 h, CP3 2.5 h, CP4 1 h, packaging 0.5 h.

---

## Master Context Header (Paste at the Top of Each Checkpoint Prompt)

```
Follow all rules and scope boundaries defined in AGENTS.md / GEMINI.md.
No starter kit was provided; we are building a bounded single-offering Course Waitlist Service in Python 3.11+ (stdlib runtime + pytest) with an in-memory thread-safe store and a CLI whose single feature is the deterministic 10-step --demo walkthrough.
Do NOT add a frontend, HTTP API, database, multi-course catalog, interactive REPL, Docker/Kubernetes setup, or external runtime dependencies.
Do NOT write dispositions (ACCEPTED/EDITED/REJECTED) or verification evidence in AI_PROMPT_RECORD.md; the human reviewer does that.
```

---

## Checkpoint 1 Prompt: Design Specification (`DESIGN.md` Only)

```
[Master Context Header]
Follow all rules and scope boundaries defined in AGENTS.md / GEMINI.md.
No starter kit was provided; we are building a bounded single-offering Course Waitlist Service in Python 3.11+ (stdlib runtime + pytest) with an in-memory thread-safe store and a CLI whose single feature is the deterministic 10-step --demo walkthrough.
Do NOT add a frontend, HTTP API, database, multi-course catalog, interactive REPL, Docker/Kubernetes setup, or external runtime dependencies.
Do NOT write dispositions (ACCEPTED/EDITED/REJECTED) or verification evidence in AI_PROMPT_RECORD.md; the human reviewer does that.

PERSONA: Act as a pragmatic Principal Backend & Platform Engineer specializing in bounded domain modeling, state invariants, and single-process concurrency. Prioritize clarity, simplicity, and strict scope discipline over enterprise abstractions.

TASK — CHECKPOINT 1 ONLY (Create ONLY `DESIGN.md`; do NOT generate `course_waitlist/` code, CLI code, or tests yet):
Create `DESIGN.md` for this bounded course-waitlist service. Keep it crisp, proportionate to the single-offering scope, and structured with these exact sections:

1. Scope & Requirement Traceability Matrix:
   - Tier 1 (Assessment Requirements): Core enrollment and drop functionality for one offering, capacity enforcement, FIFO waitlist management and promotion, prerequisite validation, duplicate enrollment prevention, safe handling of invalid and repeated drops, focused automated tests, design documentation, and candid AI usage & verification evidence. Map each of the 7 acceptance criteria in the assessment to a design element. (Clarify that starter-kit concurrency preservation is conditional and no starter kit was supplied.)
   - Tier 2 (Engineering Hardening Implemented): Cascade `SKIP-AND-REMOVE` promotion, all-ineligible waitlist exhaustion outcome (`DROPPED` + `skipped_learner_ids` + vacant seat), waitlist self-drop without false promotion, re-enrollment at the back of the queue, shared identifier & iterable validation (AGENTS.md 3.1), defensive frozen snapshots, per-offering `threading.RLock()` atomic state transitions, one deterministic concurrency test, post-operation invariant verification, and deterministic 10-step CLI `--demo`.
   - Tier 3 (Deferred Edge Cases & Enterprise Evolution — Documented Only): ONE concise section (≤6 bullets) covering deferred edge cases and production scaling: administrative zero-capacity hold workflows, persistent storage, multi-instance concurrency / DB locking (`SKIP LOCKED`), idempotency keys / transactional outbox, authN/authZ & audit logs, and offer-expiration TTL—with one line each on why excluded from this slice. Do not expand.
2. Key Assumptions, Stack Rationale & Tradeoffs (near the top of the doc's substance, before internals):
   - Why Python 3.11+ standard library + `pytest` was chosen (zero runtime dependencies, clean data structures, proportionate to a bounded prototype).
   - Prerequisite rule (single required course code, `None` = no prerequisite), eligibility checked at enroll and at promotion only, enrolled learners never revoked, skipped learners lose position permanently and are not notified, unbounded waitlist, `capacity == 0` allowed, single process only.
   - Explicit tradeoff of `SKIP-AND-REMOVE` vs `skip-and-retain`.
3. Service Boundary, Architecture & API Design:
   - Clean separation between in-process domain core with no I/O (`course_waitlist/models.py`, `course_waitlist/service.py`; the service owns its lock) and thin CLI layer (`cli.py`).
   - A table of public methods (signatures, return type) and a table of every `EnrollmentStatus` value (when returned, whether state mutates, fields populated in `OperationResult`).
4. Internals & Data Structure Selection Rationale (state honest complexity):
   - `dict[str, None]` used as an insertion-ordered set for `enrolled` (O(1) membership, deterministic roster order; plain `set` ordering is not deterministic across runs), `collections.deque` for the waitlist (O(1) append/popleft; membership test and self-drop removal are O(n), accepted at this scale and chosen over a parallel set to avoid a second source of truth), `dict[str, set[str]]` for completed courses, `threading.RLock()` protecting the complete check-and-update sequence across `enroll`, `drop`, `set_completed_courses`, `get_status`, and `verify_invariants`.
   - Explicitly note concurrency boundaries: in-process locking prevents check-then-act races within a single process, whereas multi-process/distributed concurrency is out of scope, and passing thread tests verify invariants under contention rather than proving exhaustive race-freedom.
5. State Machine, Invariants & Prerequisite Promotion Rule:
   - Exact invariants (`0 <= len(enrolled) <= capacity`, disjoint `enrolled` and `waitlist`, no duplicates in waitlist, open seat implies empty waitlist), single-source-of-truth `completed_courses` evaluation, state transition table, `SKIP-AND-REMOVE` policy, and the all-ineligible rule. Include Mermaid flowcharts 2 and 3 from `PLANNING_FLOWCHARTS.md`.
6. Validation & Hygiene (one short paragraph, no RBAC/enterprise discussion): shared identifier rule (printable-only), safe iterable consumption in `set_completed_courses`, fixed non-echoing `INVALID_INPUT` messages, defensive frozen snapshots, zero-dependency stdlib.
7. Limitations & Follow-up Risks (in-memory volatility, single-process locking, static prerequisite state, no notification of skipped learners, no offer TTL). Do NOT add a separate enterprise scaling section; Tier 3 covers it.

Pause after creating `DESIGN.md` so I can review and approve before moving to Checkpoint 2.

HUMAN REVIEW CHECKLIST (not part of the prompt): every claimed complexity is true; every status in AGENTS.md appears in the status table; assumptions match AGENTS.md; no scope creep in Tier 3.
```

---

## Checkpoint 2 Prompt: Core Models, Thread-Safe Service & CLI (`--demo` Priority)

```
[Master Context Header]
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

HUMAN REVIEW CHECKLIST (not part of the prompt): run `python3 cli.py --demo` several times with different `PYTHONHASHSEED` values and diff the output; read the promotion loop for any state mutated before a decision; confirm nothing raises on non-`str` learner IDs (`None`, `123`, `b"x"`) or bad `courses` iterables (`None`, `123`, failing generator); confirm `DESIGN.md` still matches the code and update it if not (log that as `EDITED`).
```

---

## Checkpoint 3 Prompt: Focused 3-Tier Test Suite & Empirical Verification

```
[Master Context Header]
Follow all rules and scope boundaries defined in AGENTS.md / GEMINI.md.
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

HUMAN VERIFICATION STEPS (do these yourself and log them):
1. Run `pytest -v` and again with `PYTHONHASHSEED=0` and `PYTHONHASHSEED=123`; results must be identical. `pytest -v && PYTHONHASHSEED=0 pytest -v && PYTHONHASHSEED=123 pytest -v`
2. Run `python3 cli.py --demo` and confirm exit code 0 and exact milestone output.
3. 
mkdir -p artifacts
# 1. Capture full pytest execution log
pytest -v | tee artifacts/test_execution.log
# 2. Capture full 10-step --demo execution log
python3 cli.py --demo | tee artifacts/demo_execution.log

Save outputs to `artifacts/test_execution.log` and `artifacts/demo_execution.log`, then **scrub** them (absolute paths such as the pytest `rootdir:` line, usernames, hostnames) and grep for `/Users/`, `/home/`, `@`, and your username before packaging.
```

---

## Checkpoint 4 Prompt: Operational Guide (`README.md`) & Assembly of the AI Record

````
[Master Context Header]
Follow all rules and scope boundaries defined in AGENTS.md / GEMINI.md.
No starter kit was provided; we are building a bounded single-offering Course Waitlist Service in Python 3.11+ (stdlib runtime + pytest) with an in-memory thread-safe store and a CLI whose single feature is the deterministic 10-step --demo walkthrough.
Do NOT add a frontend, HTTP API, database, multi-course catalog, interactive REPL, Docker/Kubernetes setup, or external runtime dependencies.
Do NOT write dispositions (ACCEPTED/EDITED/REJECTED) or verification evidence in AI_PROMPT_RECORD.md; the human reviewer does that.

PERSONA: Act as a Technical Lead & Engineering Reviewer documenting setup instructions, explicit scope tradeoffs, and an honest, verifiable audit log of AI-assisted engineering decisions.

TASK — CHECKPOINT 4 ONLY:
1. `README.md`:
   - Concise summary of what was asked and what was built (referencing the Tier 1 vs. Tier 2 breakdown in `DESIGN.md`).
   - System & runtime specification (Python 3.11+, zero runtime dependencies, `pytest` for testing).
   - Reproducible setup and execution commands (run from the repository root):
     ```bash
     python3 --version          # must be >= 3.11
     python3 -m venv .venv
     source .venv/bin/activate  # Windows: .venv\Scripts\activate
     pip install -r requirements.txt
     python cli.py --demo
     pytest -v
     ```
   - Acceptance-Criteria Checklist mapping all 7 numbered acceptance criteria in the assessment to code and named tests, followed by a separate short list of the assessment's candidate expectations (stated assumptions, AI use with independent verification, no secrets in prompts, submission completeness):
     AC1. Enrollment when capacity remains and the prerequisite is satisfied.
     AC2. Waitlisting when full (once only); duplicate safety.
     AC3. Drop opens a seat and promotes the earliest eligible waitlisted learner.
     AC4. Ineligible learner is never enrolled or promoted; `SKIP-AND-REMOVE` applied consistently (including all-ineligible exhaustion).
     AC5. Invalid requests and duplicate drops return clear results without corrupting state.
     AC6. Focused automated tests (capacity available/full, duplicates, FIFO, prerequisite failure, invalid/repeated drops, concurrency).
     AC7. AI use recorded with prompts, dispositions and verification.
     Candidate expectations (not acceptance criteria): stated assumptions in `DESIGN.md`; no secrets/PII in prompts; complete, runnable submission.
   - Rubric note: if `Course-Registration-Rubric-Score.md` was received, include the completed self-assessment; otherwise write: `Course-Registration-Rubric-Score.md was referenced by the assessment but not supplied; a self-assessment mapped to the acceptance criteria is provided instead.` Do not name the employer.
   - Concise limitations and follow-up risks (in-memory volatility, single-process locking and limits of thread contention tests, static prerequisite state, skipped learners not notified, no offer expiration, unbounded waitlist).
2. `AI_PROMPT_RECORD.md`: DO NOT author dispositions or evidence. Only (a) check that every checkpoint (0–4) has an entry containing exact prompt, response summary, human-written disposition, affected files, and verification evidence, listing any missing items as TODOs for the human; (b) check that no entry contains local paths, usernames, emails, credentials, or real names; (c) check that token figures, if present, are labeled as estimates.

Pause for final review and sanitization audit before packaging the submission.

PACKAGING CHECKLIST (human): copy/extract into a clean folder, create a new venv, run README commands exactly, confirm `pytest -v` and `--demo` match saved artifacts; confirm `DESIGN.md`, `README.md`, and code agree; confirm `AGENTS.md`, `MASTER_PROMPT.md`, `PLANNING_FLOWCHARTS.md`, and `AI_PROMPT_RECORD.md` are included as AI-use evidence; final grep for paths/emails/names.
````