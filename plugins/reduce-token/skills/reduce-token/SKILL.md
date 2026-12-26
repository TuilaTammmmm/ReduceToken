---
name: reduce-token
description: Code Knowledge Graph, Session Memory & Token Saver. Use whenever exploring, navigating, diagnosing, or modifying a codebase to avoid reading entire directories or re-reading long chat histories. Queries compact subgraphs, architecture maps, and session memory, saving up to 95% tokens.
---

# ReduceToken: Code Knowledge Graph & Token Saver

Navigate codebases via `.codegraph/` and Session Memory without full-directory scans.

> [!IMPORTANT]
> **GOLDEN RULE**: Never run recursive scans (`ls -R`, `tree`, `Get-ChildItem -Recurse`). Prefer MCP tools, or CLI `rt` (`reducetoken`).

### Step 1: Architecture Overview (<1,000 tokens)
* **MCP**: `get_architecture_map()` / `get_session_memory()`, or `read_file` `.codegraph/architecture_map.md` & `.codegraph/session_context.md`.
* Missing `.codegraph/`? Run `rt init`.

### Step 2: Targeted Subgraph & Multi-Hop Graph
* **1-hop lookup**: `query_code_graph(query="<symbol>")` or `rt query <symbol>`.
* **Multi-hop flow**: Pass `depth=2, format="ai"` or `rt query <symbol> --depth 2 --format ai` (zero-ANSI `n0->n1` edge graph; see [dsl_spec.md](references/dsl_spec.md)).
* **No match / Ambiguity**: Query candidate module name or check `.codegraph/architecture_map.md`; use `IMPORTED BY` to pick the right file.

### Step 3: Line-Bound Reading
* Read ONLY `TARGET FILE` using `[Lxx]` bounds via `read_file(Path, StartLine, EndLine)`. Inspect 1-hop `IMPORTS` / `IMPORTED BY` only if needed ([sample_workflow.md](examples/sample_workflow.md)).

### Step 4: Visualizing for the User
* **In chat**: Draw a **Mermaid** diagram (`graph LR` / `flowchart TD`) from `format="ai"` or `--format mermaid` output when explaining architecture or call flows.
* **Interactive UI**: Run `rt web` only when the user wants to explore the full repo graph visually.

### Step 5: Autonomous Maintenance
1. **Do NOT run `rt update` after edits** — delta-sync runs automatically on query/commit.
2. Save key decisions via `add_memory_decision(topic, content)` or `rt memory add`.
3. If `session_context.md` exceeds 50 lines, run `rt compact` ([memory_guide.md](references/memory_guide.md)).
4. Resolve path aliases (`@/*`, `~/*`) via `tsconfig.json` / `package.json` ([aliases_and_monorepos.md](references/aliases_and_monorepos.md)).
