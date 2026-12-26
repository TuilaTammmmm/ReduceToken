---
trigger: always_on
---

# Token-Saving Golden Rules (ReduceToken)

1. **Mandatory First Step**: Read `.codegraph/architecture_map.md` and `.codegraph/session_context.md` FIRST via `read_file` before any search or file read.
2. **Graph Before Grep/Read**: NEVER brute-force search (`grep`, `rg`, `ls -R`, `find`) or read whole files to locate symbols. Run `rt query <symbol> --depth 2 --format ai` (or MCP `query_code_graph`) FIRST.
3. **Strict Line-Bound Reading**: Use `read_file(Path, StartLine, EndLine)` to read ONLY 20–50 lines around `[Lxx]`.
4. **Autonomous Silent Maintenance**: Delta-sync runs automatically on queries/commits (do NOT run `rt update` after edits). Record key decisions in `.codegraph/session_context.md`.
5. **Minimal Output**: Keep replies concise with `file://` links and targeted diffs.
