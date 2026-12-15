# Need the following or similar mermaid extension for viewing this file correctly
*   Link: https://open-vsx.org/vscode/item?itemName=bierner.markdown-mermaid
*   Name: Markdown Preview Mermaid Support
*   Extension ID: bierner.markdown-mermaid
---

# Architecture & Execution Flowcharts

This document contains five separate Mermaid flowcharts covering the end-to-end delivery workflow, runtime enrollment/drop logic, CLI `--demo` walkthrough, and the Antigravity AI verification loop. All diagrams are aligned with `AGENTS.md` and `MASTER_PROMPT.md`.

---

## Flowchart 1: Overall Assessment Execution & Governance Plan

```mermaid
flowchart TD
    Start([Start: Pre-Execution Audit]) --> Inspect["Inspect Workspace, Confirm No Starter Repo<br/>Ask Contact for Rubric File and Starter Confirmation"]
    Inspect --> Setup["Setup .gitignore, Local Git Repo, Python Venv,<br/>AGENTS.md"]
    Setup --> DisableAuto[Disable Antigravity Auto-Proceed Mode]
    DisableAuto --> CP0[Checkpoint 0 - Human: Start AI_PROMPT_RECORD.md<br/>Log AI-assisted planning artifacts]
    CP0 --> CP1

    subgraph Checkpoints [Gated Implementation - each ends with human log]
        CP1[Checkpoint 1: Design Specification<br/>DESIGN.md Only] --> Rev1{Review Diff &<br/>Human Logs Disposition}
        Rev1 --> CP2[Checkpoint 2: Core Models, Service & CLI<br/>course_waitlist/ + cli.py]
        CP2 --> Rev2{Review Diff, Determinism Check &<br/>Human Logs Disposition}
        Rev2 --> CP3[Checkpoint 3: Spec-Derived Test Suite<br/>Unit + System + Regression + Barrier Concurrency]
        CP3 --> Verify[Run pytest -v & python cli.py --demo<br/>Verify Hash-Seed Determinism]
        Verify --> Scrub[Scrub Logs of Paths/Usernames<br/>Save to artifacts/]
        Scrub --> CP4[Checkpoint 4: README.md<br/>+ Consistency Check of AI Record]
    end

    CP4 --> Sanitize{Sanitization &<br/>Checklist Audit}
    Sanitize --> Fresh[Clean Folder + New Venv:<br/>Re-run README Commands]
    Fresh --> Done([Package Final Submission])
```

> **Scope Note:** Secondary edge cases and enterprise evolutions (administrative zero-capacity hold workflows, persistent storage, distributed locking, idempotency keys, RBAC/audit logs, and seat-offer TTL) are documented in `DESIGN.md` rather than implemented in code to keep the deliverable proportionate to the single-offering slice.

---

## Flowchart 2: `enroll(learner_id)` Decision & State Flow

> **Initialization Precondition:** Offering configuration (`offering_id` valid identifier, `capacity` `int` not `bool` `>= 0`, `required_prerequisite` `None` or valid identifier) is validated when constructing `CourseWaitlistService`; invalid values raise `ValueError`.
>
> **Valid identifier:** `str`, non-empty, `<= 64` chars, no leading/trailing whitespace, `isprintable()`. **Eligible:** `required_prerequisite is None` or `required_prerequisite in completed_courses.get(learner_id, frozenset())`.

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

---

## Flowchart 3: `drop(learner_id)` & Cascade `SKIP-AND-REMOVE` FIFO Promotion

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

> The chart is plan-then-apply so an unexpected exception cannot leave a half-applied promotion. The seat/queue invariant holds afterwards: either a seat was filled, or the whole queue was consumed.

---

## Flowchart 4: Deterministic 10-Step CLI `--demo` Walkthrough

```mermaid
flowchart TD
    S1([Step 1: Init CS-301 Capacity=2, Prereq=CS-101<br/>Set completed courses: L1,L2,L4,L5,L6 = CS-101; L3 = none]) --> S2[Step 2: Enroll L1 & L2<br/>Both ENROLLED 2/2]
    S2 --> S3[Step 3: Enroll L3 Missing CS-101<br/>PREREQUISITE_FAILED]
    S3 --> S4[Step 4: Enroll L4, L5, L6<br/>WAITLISTED #1 L4, #2 L5, #3 L6]
    S4 --> S5[Step 5: Duplicate Enrolls L1 & L4<br/>ALREADY_ENROLLED & ALREADY_WAITLISTED #1]
    S5 --> S6[Step 6: Waitlist Self-Drop L5<br/>Queue becomes L4, L6; Seats 2/2]
    S6 --> S7[Step 7: Revoke L4 Prereq<br/>set_completed_courses L4 to empty]
    S7 --> S8[Step 8: Drop L1<br/>Skip & Remove L4 -> Promote L6]
    S8 --> S9[Step 9: Duplicate Drop L1 & Unknown L999<br/>Both return NOT_ENROLLED]
    S9 --> S10([Step 10: verify_invariants<br/>Final: enrolled L2, L6; waitlist empty])
```

---

## Flowchart 5: Antigravity AI Governance & Verification Loop

```mermaid
flowchart TD
    Draft[Draft Scoped Checkpoint Prompt<br/>Zero Secrets / PII] --> RunAG[Execute Prompt in Antigravity<br/>Manual Review Mode]
    RunAG --> Inspect[Human Inspects Diffs Against DESIGN.md & AGENTS.md<br/>Using the Checkpoint Review Checklist]

    Inspect --> Decision{Review Disposition}
    Decision -->|Clean & Accurate| Accept[Tag: ACCEPTED]
    Decision -->|Logic/Edge Flaw Fixed| Edit[Modify Code & Tag: EDITED]
    Decision -->|Out of Scope / Flawed| Reject[Discard & Tag: REJECTED]

    Reject --> Reprompt[Revise Prompt or Hand-Write Fix] --> RunAG

    Accept --> Test[Run Actual Verification<br/>pytest -v & python cli.py --demo]
    Edit --> Test

    Test --> Log[HUMAN records exact Prompt, Response Summary,<br/>Disposition, Rationale & Test Proof in AI_PROMPT_RECORD.md<br/>Logs scrubbed of paths/usernames]
    Log --> Next([Proceed to Next Checkpoint])
```