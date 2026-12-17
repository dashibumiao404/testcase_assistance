# Tools Layer

`tools/` is the project-level CLI implementation layer. Do not move these scripts into individual skill `scripts/` folders unless a tool becomes private to one skill and is no longer exposed through `uv run`.

Skills describe capability boundaries and workflows. Tools provide reusable commands shared by those skills.

## Skill To Tool Mapping

| Skill | Primary tools |
| --- | --- |
| `context-retriever` | `uv run knowledge-store search`, `uv run case-api snapshot`, `uv run case-api columns`, `uv run case-api groups`, `uv run case-api cases`, `uv run case-api recycle-bin`, `uv run agent-context resolve` |
| `requirement-analyzer` | No direct tool ownership; consumes `context-retriever` output |
| `usecase-generator` | `uv run case-draft validate`, `uv run case-draft export`, `uv run export-cases-excel` |
| `case-platform-sync` | `uv run case-sync`, `uv run case-api`, `uv run case-api restore-case`, `uv run case-api restore-group` |
| `knowledge-store` | `uv run init-knowledge-db`, `uv run knowledge-store search`, `uv run knowledge-store import-workspace`, `uv run knowledge-store list-tag` |

## Rules

1. Keep shared executable logic in `tools/` and expose stable commands through `pyproject.toml`.
2. Keep skill folders focused on instructions, workflows, references, and capability boundaries.
3. Do not duplicate shared scripts under multiple skills.
4. Do not bypass these commands with one-off Python, SQLite, or HTTP scripts during normal work.
5. If a tool needs new behavior, extend the corresponding `tools/*.py` implementation and keep the `uv run` entry point stable.
