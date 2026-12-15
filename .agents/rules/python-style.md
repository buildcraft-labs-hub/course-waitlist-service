---
trigger: glob
globs: **/*.py
---

# Python Coding Style & Hygiene

- **Naming & Layout:** Use `snake_case.py` for all modules. Keep lines readable (~100–110 characters) and use f-strings consistently.
- **Docstrings:** Give every public class and method a concise design-note docstring explaining edge cases, invariants, and return semantics (avoid restating the function name). Give standalone CLI entrypoints (`cli.py`) a top-level module docstring with purpose, `Usage:`, and `Output:`.
- **Comments & Step Dividers:** Write inline comments only to explain *why* a non-obvious decision exists (never narrate obvious syntax). Use `# ── <step>` dividers to separate logical phases in multi-step algorithms (e.g., `# ── 1. Plan` and `# ── 2. Apply`).
- **Types & Immutability:** Use Python 3.11+ type hints across public APIs and `@dataclass(frozen=True)` value objects as defined in `AGENTS.md` and `DESIGN.md`.
- **CLI Parsing:** Use `argparse` exclusively in `cli.py` with explicit `default=` and descriptive `help=` strings; keep `course_waitlist/` completely free of CLI or I/O side effects.
