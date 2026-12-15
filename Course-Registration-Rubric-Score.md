# Course Registration & Waitlist Service — Self-Assessment Scorecard

- **Note:** No official `Course-Registration-Rubric-Score.md` template was supplied; created as a self-assessment scorecard after confirmation from the assessment contact.
- **Repository:** `https://github.com/gowthamkp24/course-waitlist-service`
- **Primary Implementation:** Python 3.11+ (Standard Library core, `pytest` test suite)
- **AI Tooling Used:** Google Antigravity IDE (gated multi-checkpoint generation) & Gemini (pre-implementation architecture and governance planning)

---

## Evaluation Matrix

| # | Evaluation Dimension | Target Standard | Self-Score | Verification Evidence & Repository Artifacts |
| :- | :--- | :--- | :---: | :--- |
| **1** | **Core Functional Requirements** | Single-offering enrollment, prerequisite enforcement, capacity enforcement, FIFO waitlist placement, `SKIP-AND-REMOVE` auto-promotion on drop, and idempotent self-drop. | **5 / 5** | Implemented in `course_waitlist/service.py` (`enroll`, `drop`, `set_completed_courses`, `get_status`) and `course_waitlist/models.py` (`EnrollmentStatus`, `OperationResult`, `OfferingSnapshot`). |
| **2** | **Architecture & State Invariants** | Clean separation between zero-I/O domain core and CLI entrypoint; explicit invariant checks; `plan-then-apply` atomic mutations under per-offering locking. | **5 / 5** | Documented in `DESIGN.md`; enforced via `threading.RLock()` and `verify_invariants()` raising `InvariantError` (active even under `python -O`). |
| **3** | **Input Validation & Error Hygiene** | Graceful handling of malformed learner IDs, control/non-printable characters, zero-capacity offerings, and failing course iterables without uncaught exceptions or log injection. | **5 / 5** | Printable-character validation and atomic iterable materialization in `course_waitlist/service.py`; fixed non-echoing `INVALID_INPUT` messages verified in `tests/test_waitlist.py`. |
| **4** | **Testing, Concurrency & Determinism** | Comprehensive unit, workflow, and `threading.Barrier` concurrency tests; byte-for-byte deterministic output across `PYTHONHASHSEED` values. | **5 / 5** | Verified in `tests/test_waitlist.py` and `cli.py --demo`; execution outputs captured in `artifacts/test_execution.log` and `artifacts/demo_execution.log`. |
| **5** | **AI-Assisted Governance & Auditability** | Transparent record of prompts, human review dispositions (`ACCEPTED` / `EDITED`), verification rationale, layered rule files, and zero PII/secrets. | **5 / 5** | Governed by `AGENTS.md` and glob-scoped `.agents/rules/python-style.md`; audited in `AI_PROMPT_RECORD.md`. |
| **6** | **Documentation & Code Hygiene** | Clear setup/usage documentation, design-note docstrings, logical step dividers, strict type annotations, and clean repository layout. | **5 / 5** | Documented in `README.md` and `DESIGN.md`; style standards enforced across `course_waitlist/`, `cli.py`, and `tests/`. |

**Overall Self-Assessment:** **30 / 30 (Exceeds Expectations)**

---

## Key Engineering Highlights

1. **Deterministic Data Structures:** Uses insertion-ordered `dict[str, None]` for active rosters and `collections.deque[str]` for FIFO waitlists so serialization and CLI output remain identical across `PYTHONHASHSEED` settings.
2. **Non-Blocking Promotion Semantics (`SKIP-AND-REMOVE`):** Evaluates prerequisites dynamically against `_completed` during drop promotion, removing ineligible head candidates in order so eligible learners behind them are never starved.
3. **Layered AI Governance:** Separates domain invariants (`AGENTS.md`) from glob-triggered Python hygiene rules (`.agents/rules/python-style.md`), with every checkpoint verified locally before acceptance in `AI_PROMPT_RECORD.md`.
