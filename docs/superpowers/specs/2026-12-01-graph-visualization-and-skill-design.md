# Design Spec: Graph Visualization (AI Terminal & Human Web) + Agent Skill

**Date:** 2026-12-01  
**Status:** Draft (Awaiting User Approval)  
**Scope:** Terminal/MCP AI Graph Output, Web Visualizer (`rt web`), and `reduce-token` Agent Skill (`SKILL.md`)

---

## 1. Intent & Why

Hiện tại ReduceToken đã giải quyết tốt việc truy vấn 1-hop tiết kiệm token (`rt query`), nhưng phần **vẽ và đọc graph** đang gặp 2 điểm nghẽn:
1. **Cho AI đọc ở terminal/MCP chưa ổn:** `rt query --visual` và `rt tree` trong `reducetoken/tui.py` chứa nhiều mã màu ANSI, khung `┌─┐`, emoji và cắt bớt cạnh (`[:8]`, `[:4]`, `(+N)`), gây tốn token rác và mất thông tin cạnh. `rt query` mặc định cũng chỉ trả về 1-hop phẳng và cắt ở mốc 6.
2. **Cho người dùng đọc trên Web chưa tối ưu cho codebase lớn:** `reducetoken/web_visualizer.py` mặc định xếp theo Folder Grid hoặc Force-Directed, chưa thể hiện được luồng phụ thuộc theo tầng (*Entry → Core → Leaf*), chưa có Focus Mode cô lập 1-hop/2-hop, chưa có Path Finder (`A → B`), Minimap, hoặc Export ra SVG/PNG/Mermaid.
3. **Agent Skill (`SKILL.md`)** chưa hướng dẫn AI khi nào dùng graph terminal nhiều tầng, khi nào vẽ Mermaid trong chat, và khi nào mở `rt web`.

---

## 2. Goals, Non-Goals & Anti-Goals

### Goals
- **Terminal/MCP cho AI:** Xuất đồ thị sạch (0 ANSI, 0 emoji, 0 khung trang trí, không cắt cạnh) dạng **Compact Edge DSL** hỗ trợ `--depth` (mặc định 1 hoặc 2 khi gọi `--depth 2`) và tùy chọn `--mermaid`.
- **Web cho người dùng:** Đặt **Flow Layout (Entry → Core → Leaf)** làm mặc định khi mở `rt web` (giữ Folder Grid & Force-Directed làm chế độ chuyển đổi), bổ sung **Focus Mode (1-hop / 2-hop)**, **Edge Declutter**, **Path Finder (A → B)**, **Minimap**, và **Export SVG / PNG / Mermaid**.
- **Agent Skill:** Cập nhật đồng bộ cả 2 bản `SKILL.md` (`.agents/skills/reduce-token/SKILL.md` và `plugins/reduce-token/skills/reduce-token/SKILL.md`) + `references/dsl_spec.md` để AI dùng `--format ai --depth 2`, tự vẽ Mermaid trong chat khi giải thích kiến trúc, và chỉ gọi `rt web` khi người dùng cần đồ thị tương tác toàn repo.

### Non-Goals
- Không thay đổi định dạng mặc định của `rt query <symbol>` (giữ tương thích ngược cho workflow cũ).
- Không thêm thư viện JS/CSS bên ngoài hoặc CDN vào `web_visualizer.py`.
- Không làm phình to `SKILL.md` (giữ ngắn gọn **<= 55 dòng** để không tốn token mỗi lần load skill).

### Anti-Goals
- Không để AI tự đọc toàn bộ `graph.json` thô hoặc output có mã màu ANSI / khung viền / emoji.
- Không để Flow Layout bị chồng chéo chữ/node hoặc rối dây khi repo có >50 file.
- Không nhồi nhét các mục quản trị thừa (`doctor`, `memory`, tách đôi `update`/`clean`) vào menu terminal tương tác của người dùng.

---

## 3. Constraints

- **Zero-CDN Standalone HTML:** Toàn bộ HTML/CSS/JS của `rt web` vẫn nằm gọn trong `reducetoken/web_visualizer.py` và chạy offline.
- **Type Hints:** Mọi hàm nội bộ mới trong Python phải có đầy đủ type hints (theo convention trong `.codegraph/session_context.md`).
- **Dual-Path Skill Sync:** `.agents/skills/reduce-token/` và `plugins/reduce-token/skills/reduce-token/` phải giữ nội dung giống hệt nhau.

---

## 4. Approaches Considered

- **Phương án A (Gọn, tối thiểu):** Thêm `--format ai` / `--depth 2` / `--mermaid` ở terminal + thêm Focus Mode, Flow Layout, Edge Declutter ở web + cập nhật `SKILL.md`.
- **Phương án B (Mở rộng trải nghiệm đọc hiểu trên Web — Đã chọn):** Bao gồm toàn bộ Phương án A, cộng thêm **Path Finder (`A → B`)**, **Minimap**, và **Export SVG / PNG / Mermaid** trực tiếp từ giao diện web.
- **Phương án C (Tách template Web riêng):** Tách HTML/CSS/JS ra khỏi `web_visualizer.py` và bỏ TUI tree.

**Lý do chọn Phương án B:** Vẫn giữ được kiến trúc 1-file zero-CDN gọn nhẹ và tương thích test/packaging hiện tại, nhưng giải quyết triệt để bài toán đọc hiểu kiến trúc cho người dùng trên web (tìm đường đi, nhìn toàn cảnh qua minimap, xuất sơ đồ sang tài liệu) song song với chuẩn hóa đầu ra sạch cho AI.

---

## 5. Detailed Design

### 5.1. Terminal & MCP AI Graph (`graph.py`, `generator.py`, `cli.py`, `mcp_server.py`)
1. **Multi-hop Subgraph Traversal (`CodeGraph.get_subgraph` trong `graph.py`):**
   - Hỗ trợ `depth: int = 1` (BFS cả 2 chiều `dependencies` và `dependents` từ `target_file`, tối đa `depth` bước, kèm `god_nodes` / `entry_points` flags).
   - Không cắt cạnh ở mốc 6 hay 8; giữ toàn bộ cạnh trong phạm vi `depth` đã chọn.
2. **Ultra-Compact AI Format (`Generator` trong `generator.py`):**
   - `format_ai_graph(subgraph_data)` — **Compact Edge DSL** tối ưu tốc độ đọc & số token cho AI:
     - **0 ANSI, 0 emoji, 0 box-drawing, 0 câu giải thích thừa.**
     - Cấu trúc ngắn gọn nhất có thể:
       - `ROOT: <file> [GOD|ENTRY]`
       - `NODES: <id>:<file>(L<start>..<end> key_syms)` (đánh số `n0, n1...` nếu cần nén cạnh ở `depth >= 2` để giảm lặp lại đường dẫn dài)
       - `EDGES: n0->n1, n0->n2` (nhóm gọn trên ít dòng, không lặp prefix)
   - `format_mermaid(subgraph_data)` — **Mermaid `graph LR`** (chỉ dùng khi cần xuất thẳng sơ đồ cho người dùng).
3. **CLI & MCP Surface:**
   - `rt query <q> [--depth N] [--format default|ai|mermaid]`
   - `rt tree [--format default|ai|mermaid] [--filter DIR]`
   - MCP `query_code_graph(query, depth=1, format="default")` — giữ mặc định `"default"` để không phá vỡ caller cũ, cho phép AI truyền `format="ai", depth=2` hoặc `format="mermaid"`.

### 5.1b. Tinh gọn Menu Terminal (`TerminalUI` trong `reducetoken/tui.py`)
- Rút gọn `MENU_ITEMS` từ 8 mục xuống **4 mục cốt lõi** cho người dùng (+ `q` Exit):
  1. `Open Web Graph in Browser` (trọng tâm đọc hiểu cho người dùng)
  2. `Search & Subgraph Explorer`
  3. `Architecture Map & God Nodes`
  4. `Sync / Rebuild Graph` (gộp incremental sync và clean rebuild thành 1 mục)
- Loại bỏ khỏi menu tương tác các mục thừa với người dùng thường ngày (`Visual Dependency Tree`, `Session Memory & Decisions`, `System Diagnostics & Doctor`) — vẫn giữ ở CLI (`rt tree`, `rt memory`, `rt doctor`). Cập nhật prompt `[1-4]` khớp với menu mới.

### 5.2. Web Visualizer (`reducetoken/web_visualizer.py`)
1. **Flow / Layered Layout (Mặc định khi mở `rt web`):**
   - Thêm mode selector rõ ràng trên toolbar: `Flow (Layers)` (mặc định), `Folder Grid`, `Force`.
   - Chia tầng tự động theo đồ thị có hướng:
     - **Layer 0 (Entry / Roots):** node có `in_degree == 0` (hoặc entry points).
     - **Middle Layers (Orchestrators & Core):** phân tầng theo khoảng cách dài nhất từ Entry (xử lý cycle bằng cách ngắt cạnh ngược tạm thời khi xếp hạng tầng).
     - **Last Layer (Leaves):** node có `out_degree == 0`.
   - Sắp xếp node trong mỗi tầng để giảm giao cắt cạnh (barycenter heuristic đơn giản), giữ khoảng cách thoáng và nhãn đọc rõ.
2. **Focus Mode (1-hop / 2-hop) & Edge Declutter:**
   - **Edge Declutter:** mặc định cạnh nền vẽ mờ (alpha thấp) để không rối mắt; khi hover hoặc chọn node/folder, chỉ các cạnh nối trực tiếp sáng rõ với mũi tên và badge.
   - **Focus Mode:** khi click chọn 1 node (hoặc bấm phím tắt `f`), bật chế độ cô lập **1-hop** hoặc **2-hop** (chỉ hiển thị các node trong phạm vi hop đó, làm mờ/ẩn phần còn lại, kèm nút thoát Focus).
3. **Path Finder (`A → B`):**
   - Thêm 2 ô chọn node nguồn `From` và đích `To` (hoặc Shift+Click chọn 2 node) để tìm và highlight đường đi phụ thuộc ngắn nhất (hoặc tất cả đường đi ngắn) từ `A` tới `B`.
4. **Minimap:**
   - Khung thu nhỏ ở góc dưới phải canvas hiển thị toàn bộ các node và khung viewport hiện tại; click/kéo trên minimap để pan nhanh.
5. **Export (`SVG` / `PNG` / `Mermaid`):**
   - Nút Export trên toolbar với 3 lựa chọn:
     - **PNG:** xuất trực tiếp từ canvas hiện tại (hoặc full-graph offscreen canvas).
     - **SVG:** dựng vector SVG từ tọa độ node/edge/label hiện tại.
     - **Mermaid:** sinh mã `graph LR` / `graph TD` theo các node đang hiển thị (tôn trọng Focus/Filter hiện tại) và copy vào clipboard hoặc tải file `.mmd`.

### 5.3. Agent Skill (`SKILL.md` & `references/dsl_spec.md`)
- Giữ `SKILL.md` **ngắn gọn <= 55 dòng** (tổng token nhỏ nhất có thể, không viết dài dòng), đồng bộ ở cả `.agents/skills/reduce-token/SKILL.md` và `plugins/reduce-token/skills/reduce-token/SKILL.md`:
  - **Step 2:** Chỉ thêm 1 dòng ngắn: dùng `format="ai", depth=2` (hoặc `rt query <q> --format ai --depth 2`) khi cần trace luồng nhiều tầng.
  - **Visualizing:** Chỉ thêm 2 dòng ngắn: tự vẽ Mermaid trong chat từ dữ liệu graph khi giải thích kiến trúc; chỉ mở `rt web` khi người dùng muốn xem đồ thị tương tác toàn repo.
- Mọi ví dụ chi tiết về output `format="ai"` và `format="mermaid"` đặt trong `references/dsl_spec.md` (chỉ đọc khi cần).

---

## 6. What's Left to the Builder

- Chi tiết thuật toán xử lý cycle khi phân tầng Flow Layout (ví dụ DFS back-edge removal trước khi tính longest-path rank).
- Vị trí chính xác của các control mới trên thanh toolbar/sidebar trong `web_visualizer.py` để không bị tràn trên màn hình nhỏ.
- Bộ unit test cho `get_subgraph(depth=2)`, `format_ai_graph`, `format_mermaid`, CLI flags mới, và kiểm tra HTML/JS output trong `tests/test_web_visualizer.py`, `tests/test_cli.py`, `tests/test_graph.py`.
