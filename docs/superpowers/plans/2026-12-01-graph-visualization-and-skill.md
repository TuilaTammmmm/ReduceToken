# Graph Visualization & Agent Skill Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Optimize ReduceToken's graph outputs so AI reads multi-hop dependencies in minimal tokens with zero ANSI/truncation, humans explore codebases clearly on Web (`Flow Layout` default, Focus, Path Finder, Minimap, Export), the terminal menu is streamlined, and `SKILL.md` stays <= 55 lines.

**Architecture:** Extend `CodeGraph` with bounded BFS multi-hop traversal (`get_subgraph`) and `Generator` with `format_ai_graph` / `format_mermaid`, expose them via `cli.py` and `mcp_server.py` without breaking default `rt query`, simplify `TerminalUI.MENU_ITEMS` in `tui.py`, upgrade the zero-CDN HTML5 Canvas engine in `web_visualizer.py`, and sync both copies of `SKILL.md` + `dsl_spec.md`.

**Tech Stack:** Python 3 (stdlib `ast`, `json`, `argparse`, `unittest`), HTML5 Canvas / Vanilla JS (zero-CDN standalone HTML), Markdown (`SKILL.md`).

**Spec:** [2026-12-01-graph-visualization-and-skill-design.md](file:///c:/Tam/Code/ReduceToken/docs/superpowers/specs/2026-12-01-graph-visualization-and-skill-design.md)

## Global Constraints

- Zero-CDN standalone HTML: all HTML/CSS/JS for `rt web` stays embedded in `reducetoken/web_visualizer.py` and works offline.
- All new internal Python functions must include type hints.
- Preserve backward compatibility for default `rt query <symbol>` output and existing `query_code_graph(query)` callers.
- Keep `SKILL.md` `<= 55` lines in both `.agents/skills/reduce-token/SKILL.md` and `plugins/reduce-token/skills/reduce-token/SKILL.md` (identical content).
- Run tests with `python -m unittest discover -s tests -v`.

## Review Focus

- Cyclic imports (`A -> B -> A`) during `get_subgraph(depth=2)` BFS and Web Flow Layout layering must terminate cleanly without infinite recursion.
- Query miss (`target_file is None`) passed to `format_ai_graph` or `format_mermaid` must return a clean minimal message without raising `KeyError`/`TypeError`.
- File paths containing `/`, `.`, `-`, `@`, or spaces must produce valid sanitized Mermaid node IDs in both `Generator.format_mermaid` and Web Export.
- Disconnected/isolated nodes or unreachable pairs (`A -> B` with no path) in Web Flow Layout & Path Finder must render cleanly with an explicit no-path status.
- Streamlined `TerminalUI` menu (`1-4`, `q`) must handle invalid choices and non-TTY `run()` cleanly without `IndexError`.

---

### Task 1: Multi-hop Subgraph Traversal in `CodeGraph`

**Files:**
- Modify: `reducetoken/graph.py:147-191`
- Test: `tests/test_graph.py`

**Interfaces:**
- Consumes: `CodeGraph.query(query_str: str) -> Dict[str, Any]`, `CodeGraph.get_god_nodes(top_k: int = 6)`
- Produces:
  - `CodeGraph.get_subgraph(self, query_str: str, depth: int = 1) -> Dict[str, Any]` returning `{"query", "target_file", "depth", "nodes": List[Dict[str, Any]], "edges": List[Tuple[str, str]], "matched_files": List[str]}`
  - `CodeGraph.get_repo_subgraph(self, filter_dir: Optional[str] = None) -> Dict[str, Any]` returning the same shape for `rt tree --format ai|mermaid`.

- [ ] **Step 1: Write failing tests in `tests/test_graph.py`**

Add tests `test_get_subgraph_multihop_and_cycle` (A->B->C->A cycle with `depth=2` includes all nodes/edges once without infinite loop, marks `god` / `entry` flags) and `test_get_subgraph_miss` (unknown symbol returns `target_file=None`, `nodes=[]`, `edges=[]`).

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m unittest tests.test_graph -v`
Expected: FAIL with `AttributeError: 'CodeGraph' object has no attribute 'get_subgraph'`.

- [ ] **Step 3: Implement `get_subgraph` and `get_repo_subgraph` in `reducetoken/graph.py`**

Add `get_subgraph(self, query_str: str, depth: int = 1) -> Dict[str, Any]` using `self.query(query_str)` to resolve `target_file`, then BFS up to `max(1, depth)` hops across both `file_dependencies` and `file_dependents` (deduplicating visited files). Each node dict carries `file`, `role` (`ROOT`, `GOD`, `ENTRY`, or `""`), `symbols` (list of `{name, kind, line}`), and `hop` (`0` for target). Add `get_repo_subgraph(self, filter_dir: Optional[str] = None) -> Dict[str, Any]` for whole-repo or folder-filtered graphs.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m unittest tests.test_graph -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add reducetoken/graph.py tests/test_graph.py
git commit -m "feat(graph): add multi-hop get_subgraph and get_repo_subgraph"
```

---

### Task 2: Ultra-Compact AI Graph & Mermaid Formatters in `Generator`

**Files:**
- Modify: `reducetoken/generator.py:133-176`
- Test: `tests/test_graph.py`

**Interfaces:**
- Consumes: `CodeGraph.get_subgraph(...)` dict shape from Task 1
- Produces:
  - `Generator.format_ai_graph(subgraph_data: Dict[str, Any]) -> str`
  - `Generator.format_mermaid(subgraph_data: Dict[str, Any]) -> str`

- [ ] **Step 1: Write failing tests in `tests/test_graph.py`**

Add tests:
- `test_format_ai_graph_compact_no_ansi`: asserts output contains `ROOT:`, `NODES:`, `EDGES:`, uses compact `n0`, `n1` IDs and `n0->n1` edges, has **no** `\033` ANSI escapes, **no** emoji, and **no** edge truncation (`... and N more`).
- `test_format_ai_graph_miss`: asserts `target_file=None` returns compact `NO_MATCH:` string without raising.
- `test_format_mermaid_sanitizes_ids`: asserts `graph LR` output sanitizes `/`, `.`, `-`, `@`, spaces in node IDs while keeping readable file labels.

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m unittest tests.test_graph -v`
Expected: FAIL with `AttributeError: type object 'Generator' has no attribute 'format_ai_graph'`.

- [ ] **Step 3: Implement `format_ai_graph` and `format_mermaid` in `reducetoken/generator.py`**

- `format_ai_graph(subgraph_data: Dict[str, Any]) -> str`: assign deterministic `n0..nK` IDs (`n0` = `target_file` when present), emit `ROOT: <file> [role]`, `NODES:` (`n0:<file> [role] (sym1:L10, sym2:L42)`), and `EDGES:` (`n0->n1, n1->n2`), zero ANSI/emoji/box-drawing.
- `format_mermaid(subgraph_data: Dict[str, Any]) -> str`: emit `graph LR`, sanitize node IDs with `re.sub(r"[^a-zA-Z0-9_]", "_", file_path)`, emit `id["basename"]` and `src_id --> dst_id`, highlight `ROOT`/`GOD` with `classDef`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m unittest tests.test_graph -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add reducetoken/generator.py tests/test_graph.py
git commit -m "feat(generator): add ultra-compact AI graph and Mermaid formatters"
```

---

### Task 3: Wire `--format` & `--depth` in CLI and MCP Server

**Files:**
- Modify: `reducetoken/cli.py:151-176`, `reducetoken/cli.py:621-633`
- Modify: `reducetoken/mcp_server.py:64-69`, `reducetoken/mcp_server.py:100-110`, `reducetoken/mcp_server.py:144-152`
- Test: `tests/test_cli.py`

**Interfaces:**
- Consumes: `CodeGraph.get_subgraph`, `CodeGraph.get_repo_subgraph`, `Generator.format_ai_graph`, `Generator.format_mermaid`
- Produces:
  - CLI `rt query <q> [--depth N] [--format default|ai|mermaid]`
  - CLI `rt tree [filter] [--format default|ai|mermaid]`
  - MCP `query_code_graph(query: str, depth: int = 1, format: str = "default")`

- [ ] **Step 1: Write failing tests in `tests/test_cli.py`**

Add tests verifying `rt query <sym> --format ai --depth 2` outputs `NODES:`/`EDGES:` without ANSI, `rt query <sym> --format mermaid` outputs `graph LR`, `rt tree --format ai` outputs compact AI graph, and `McpServer.handle_request` for `query_code_graph` with `{"query": ..., "depth": 2, "format": "ai"}` returns the AI graph.

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m unittest tests.test_cli -v`
Expected: FAIL on unrecognized `--format` / `--depth` arguments or unexpected output.

- [ ] **Step 3: Update `reducetoken/cli.py` and `reducetoken/mcp_server.py`**

- In `cli.py`: add `--depth` (int, default `1`) and `--format` (`choices=["default", "ai", "mermaid"]`, default `"default"`) to `p_query`, and `--format` to `p_tree`. Route `"ai"`/`"mermaid"` through `get_subgraph` / `get_repo_subgraph` and `Generator.format_ai_graph` / `format_mermaid`, keeping `"default"` untouched.
- In `mcp_server.py`: extend `query_code_graph` `inputSchema` with optional `depth` (integer, default `1`) and `format` (enum `["default", "ai", "mermaid"]`, default `"default"`), and pass them to `self.query_graph(q, depth=depth, fmt=fmt)`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m unittest tests.test_cli -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add reducetoken/cli.py reducetoken/mcp_server.py tests/test_cli.py
git commit -m "feat(cli,mcp): support --depth and --format ai|mermaid"
```

---

### Task 4: Streamline Terminal Menu in `TerminalUI`

**Files:**
- Modify: `reducetoken/tui.py:338-492`
- Test: `tests/test_tui.py`

**Interfaces:**
- Consumes: `TerminalUI._handle_web`, `_handle_query`, `_handle_architecture`, `_handle_sync`
- Produces: Streamlined `TerminalUI.MENU_ITEMS` with 4 core items + `q` Exit:
  1. `Open Web Graph in Browser`
  2. `Search & Subgraph Explorer`
  3. `Architecture Map & God Nodes`
  4. `Sync / Rebuild Graph`
  `q`. `Exit`

- [ ] **Step 1: Write failing tests in `tests/test_tui.py`**

Add tests asserting `len(TerminalUI.MENU_ITEMS) == 5` (keys `"1"`, `"2"`, `"3"`, `"4"`, `"q"`), `build_dashboard_str()` contains `[1-4]` prompt (no `[1-7]`), and `_dispatch_choice` routes `"1"`..`"4"` properly while ignoring removed keys `"5"`..`"8"`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m unittest tests.test_tui -v`
Expected: FAIL (`len(MENU_ITEMS)` is 9, prompt says `[1-7]`).

- [ ] **Step 3: Update `TerminalUI` in `reducetoken/tui.py`**

Replace `MENU_ITEMS` with the 4 core items + `q`, update `build_dashboard_str()` prompt to `[1-4]`, update `run()` key check to `('1', '2', '3', '4')` and non-TTY prompt to `Enter choice (1-4, q): `, and update `_dispatch_choice` so `"4"` handles Sync / Rebuild (offering incremental sync or `[c]` clean rebuild).

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m unittest tests.test_tui -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add reducetoken/tui.py tests/test_tui.py
git commit -m "refactor(tui): streamline terminal menu to 4 core user actions"
```

---

### Task 5: Web Visualizer — Flow Layout Default, Focus Mode & Edge Declutter

**Files:**
- Modify: `reducetoken/web_visualizer.py` (toolbar controls, layout engine, edge/node rendering)
- Test: `tests/test_web_visualizer.py`

**Interfaces:**
- Consumes: `nodes` and `edges` embedded JSON in `generate_web_graph_html`
- Produces:
  - Layout mode selector (`flow` default, `folder`, `force`)
  - Cycle-safe topological layer assignment (`computeFlowLayout()`) placing Entry (`in_degree == 0`) -> Middle layers -> Leaf (`out_degree == 0`) with barycenter ordering
  - `edgeDeclutter` (dimmed background edges when idle; bright on hover/select)
  - `focusMode` (`off` / `1-hop` / `2-hop` isolation on selected node + `f` shortcut)

- [ ] **Step 1: Write failing tests in `tests/test_web_visualizer.py`**

Add tests asserting generated HTML contains `computeFlowLayout`, default layout mode `'flow'`, Focus Mode controls (`1-hop`, `2-hop`), and Edge Declutter state/rendering hooks, while still passing existing XSS escaping tests.

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m unittest tests.test_web_visualizer -v`
Expected: FAIL (`'computeFlowLayout'` not in generated HTML).

- [ ] **Step 3: Implement Flow Layout default, Focus Mode, and Edge Declutter in `reducetoken/web_visualizer.py`**

- Replace the single `group-folders` checkbox default with a 3-way layout mode (`flow` active by default, `folder`, `force`).
- Implement `computeFlowLayout()`: detect/break back-edges via DFS for ranking only (keep all edges for rendering), assign longest-path layer from Entry nodes, place isolated nodes in a neat bottom/side row, and order each layer by neighbor barycenter.
- Implement `getFocusSet(nodeId, hops)` for 1-hop / 2-hop isolation and dim non-focus nodes/edges; dim background edges by default (`edgeDeclutter`) unless hovered/selected.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m unittest tests.test_web_visualizer -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add reducetoken/web_visualizer.py tests/test_web_visualizer.py
git commit -m "feat(web): set Flow Layout default, add Focus Mode and Edge Declutter"
```

---

### Task 6: Web Visualizer — Path Finder (`A -> B`), Minimap & Export (`SVG`/`PNG`/`Mermaid`)

**Files:**
- Modify: `reducetoken/web_visualizer.py`
- Test: `tests/test_web_visualizer.py`

**Interfaces:**
- Consumes: `computeFlowLayout()`, active `nodes`/`edges` coordinates from Task 5
- Produces:
  - `findDependencyPath(fromId, toId)` (BFS shortest directed path + clear "No path found" status)
  - `drawMinimap()` (bottom-right viewport overview + click/drag pan)
  - `exportPNG()`, `exportSVG()`, `exportMermaid()` (respecting current visible/focus subgraph)

- [ ] **Step 1: Write failing tests in `tests/test_web_visualizer.py`**

Add tests asserting generated HTML contains `findDependencyPath`, `drawMinimap`, `exportPNG`, `exportSVG`, and `exportMermaid`, plus UI buttons/inputs for Path Finder and Export.

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m unittest tests.test_web_visualizer -v`
Expected: FAIL (`'findDependencyPath'` not in generated HTML).

- [ ] **Step 3: Implement Path Finder, Minimap, and Export in `reducetoken/web_visualizer.py`**

- Add Path Finder UI (`From` / `To` inputs or Shift+Click two nodes) highlighting the shortest path edges/nodes and displaying a clear status message when no path exists.
- Add Minimap overlay in the bottom-right corner of the canvas showing all active nodes and the current camera rectangle with click-to-pan.
- Add Export dropdown/buttons for PNG (`canvas.toDataURL`), SVG (serialized vector `<svg>` from current node/edge positions), and Mermaid (`graph LR` copied to clipboard / downloaded as `.mmd`).

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m unittest tests.test_web_visualizer -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add reducetoken/web_visualizer.py tests/test_web_visualizer.py
git commit -m "feat(web): add Path Finder, Minimap, and SVG/PNG/Mermaid export"
```

---

### Task 7: Concise Agent Skill Update (`SKILL.md` <= 55 lines & `dsl_spec.md`)

**Files:**
- Modify: `.agents/skills/reduce-token/SKILL.md`
- Modify: `plugins/reduce-token/skills/reduce-token/SKILL.md`
- Modify: `.agents/skills/reduce-token/references/dsl_spec.md`
- Modify: `plugins/reduce-token/skills/reduce-token/references/dsl_spec.md`
- Test: `tests/test_adapters.py` (or `tests/test_cli.py`)

**Interfaces:**
- Consumes: CLI `--format ai --depth 2`, `--format mermaid`, MCP `query_code_graph(query, depth, format)`, and `rt web`
- Produces: Synchronized, ultra-lean `SKILL.md` (`<= 55` lines) and updated `dsl_spec.md`

- [ ] **Step 1: Write a verification check/test for `SKILL.md` line count & parity**

In `tests/test_adapters.py`, add `test_skill_files_synced_and_concise` asserting `.agents/skills/reduce-token/SKILL.md` and `plugins/reduce-token/skills/reduce-token/SKILL.md` have identical text, are `<= 55` lines, and mention `--format ai` / `rt web` / `Mermaid`.

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m unittest tests.test_adapters -v`
Expected: FAIL (missing `--format ai` / `rt web` / `Mermaid` in `SKILL.md`).

- [ ] **Step 3: Update `SKILL.md` (<= 55 lines) and `dsl_spec.md` in both locations**

- In both `SKILL.md` files: keep total lines `<= 55`. Add 1 line in Step 2 for `format="ai", depth=2` (or `rt query <q> --format ai --depth 2`) when multi-hop flow is needed, and a 2-line **Visualizing** rule: draw Mermaid in chat from graph output when explaining architecture; run `rt web` only when the user wants interactive full-repo exploration.
- In both `dsl_spec.md` files: document `format="ai"` (`ROOT:` / `NODES:` / `EDGES:`) and `format="mermaid"` examples.

- [ ] **Step 4: Run full test suite**

Run: `python -m unittest discover -s tests -v`
Expected: All tests PASS.

- [ ] **Step 5: Commit**

```bash
git add .agents/skills/reduce-token/ plugins/reduce-token/skills/reduce-token/ tests/test_adapters.py
git commit -m "docs(skill): add concise AI graph & visualization rules (<=55 lines)"
```
