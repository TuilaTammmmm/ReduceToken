# Agent Guidelines (Antigravity & OpenCode)
## Mandatory Token-Saving Protocol (ReduceToken)
When `.codegraph/` exists in the workspace (or before exploring any codebase):
1. **Mandatory First Step**: Read `.codegraph/architecture_map.md` and `.codegraph/session_context.md` FIRST via `read_file` before any search or file read.
2. **Graph Before Grep/Read**: NEVER brute-force search (`grep`, `rg`, `ls -R`, `find`, `Get-ChildItem -Recurse`) or read whole files to find symbols. Run `rt query <symbol> --depth 2 --format ai` (or MCP `query_code_graph` with `project_dir`) FIRST to get `TARGET FILE`, `[Lxx]` line numbers, callers, and dependencies.
3. **Strict Line-Bound Reading**: Use `read_file(Path, StartLine, EndLine)` to read ONLY 20–50 lines around `[Lxx]`. Inspect 1-hop `IMPORTS` / `IMPORTED BY` only when needed.
4. **Autonomous Silent Maintenance**:
   * Do NOT run `rt update` after edits (delta-sync runs automatically on next query/commit).
   * Record key architectural decisions in `.codegraph/session_context.md` (or via `add_memory_decision`), and run `rt compact` if it exceeds 50 lines.
5. **Minimal Output**: Keep replies concise with `file://` links and targeted diffs; never dump full files.
