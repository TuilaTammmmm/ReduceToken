import os
import sys
import json
import shutil
import subprocess
import webbrowser
from pathlib import Path
from typing import Dict, Any, Optional

from reducetoken.graph import CodeGraph
from reducetoken.scanner import EXT_TO_LANG

LANGUAGE_STYLES = {
    "python": {"color": "#0284c7", "border": "#38bdf8", "name": "Python"},
    "javascript": {"color": "#eab308", "border": "#fde047", "name": "JavaScript"},
    "typescript": {"color": "#3b82f6", "border": "#93c5fd", "name": "TypeScript"},
    "rust": {"color": "#ea580c", "border": "#fb923c", "name": "Rust"},
    "go": {"color": "#06b6d4", "border": "#22d3ee", "name": "Go"},
    "html": {"color": "#e11d48", "border": "#fb7185", "name": "HTML"},
    "css": {"color": "#ec4899", "border": "#f472b6", "name": "CSS"},
    "scss": {"color": "#ec4899", "border": "#f472b6", "name": "SCSS"},
    "c": {"color": "#6366f1", "border": "#818cf8", "name": "C"},
    "cpp": {"color": "#6366f1", "border": "#818cf8", "name": "C++"},
    "c_header": {"color": "#818cf8", "border": "#a5b4fc", "name": "C Header"},
    "cpp_header": {"color": "#818cf8", "border": "#a5b4fc", "name": "C++ Header"},
    "csharp": {"color": "#10b981", "border": "#34d399", "name": "C#"},
    "java": {"color": "#b45309", "border": "#f59e0b", "name": "Java"},
    "kotlin": {"color": "#7c3aed", "border": "#a78bfa", "name": "Kotlin"},
    "swift": {"color": "#f97316", "border": "#fdba74", "name": "Swift"},
    "ruby": {"color": "#be123c", "border": "#fb7185", "name": "Ruby"},
    "php": {"color": "#4f46e5", "border": "#818cf8", "name": "PHP"},
    "markdown": {"color": "#64748b", "border": "#94a3b8", "name": "Markdown"},
    "json": {"color": "#475569", "border": "#64748b", "name": "JSON"},
    "yaml": {"color": "#475569", "border": "#64748b", "name": "YAML"},
    "toml": {"color": "#475569", "border": "#64748b", "name": "TOML"},
    "shell": {"color": "#14b8a6", "border": "#2dd4bf", "name": "Shell"},
    "unknown": {"color": "#334155", "border": "#475569", "name": "Other"}
}


def _safe_json_for_html(data: Any) -> str:
    """Serialize JSON safely for inline <script> tags without breaking on </script>."""
    return json.dumps(data).replace("</", "<\\/")


def generate_web_graph_html(graph: CodeGraph, output_path: Path) -> Path:
    """Generate an advanced standalone, zero-CDN HTML5 Canvas Interactive Graph."""
    graph_dict = graph.to_dict()
    god_nodes = graph.get_god_nodes(top_k=8)
    god_nodes_set = {n["file"] for n in god_nodes}

    node_id_to_idx = {}
    nodes_data = []
    present_langs = {}

    for idx, node in enumerate(graph_dict["nodes"]):
        f_path = node["id"]
        node_id_to_idx[f_path] = idx
        raw_lang = node.get("language", "unknown")
        suffix = Path(f_path).suffix.lower()
        if (raw_lang == "unknown" or not raw_lang) and suffix in EXT_TO_LANG:
            lang = EXT_TO_LANG[suffix]
        else:
            lang = raw_lang
        if lang not in LANGUAGE_STYLES:
            lang = "unknown"

        p_obj = Path(f_path)
        parent_str = str(p_obj.parent).replace("\\", "/")
        if parent_str in (".", ""):
            folder = "root"
        else:
            folder = parent_str.split("/")[0]

        sym_count = node.get("symbols_count", 0)
        is_god = f_path in god_nodes_set
        in_degree = len(graph.file_dependents.get(f_path, set()))
        out_degree = len(graph.file_dependencies.get(f_path, set()))
        is_isolated = (in_degree == 0 and out_degree == 0)

        # Categorize file
        is_test = "test" in f_path.lower()
        is_code = lang in ("python", "javascript", "typescript", "go", "rust", "java", "c", "cpp", "csharp", "php", "ruby", "swift", "kotlin", "scala") and not is_test

        style = LANGUAGE_STYLES[lang]
        if is_god:
            color = "#f59e0b"
            border_color = "#fbbf24"
            radius = 18 + min(in_degree, 8)
            category = "god"
        elif is_test:
            color = "#8b5cf6"
            border_color = "#a78bfa"
            radius = 11 + min(in_degree, 6)
            category = "test"
        else:
            color = style["color"]
            border_color = style["border"]
            radius = 12 + min(in_degree, 8) if is_code else 9
            category = "code" if is_code else "meta"

        present_langs[lang] = present_langs.get(lang, 0) + 1

        symbols_info = graph.file_symbols.get(f_path, [])
        sym_list = []
        for s in symbols_info:
            sym_list.append({
                "name": s.get("name", ""),
                "kind": s.get("kind", ""),
                "line": s.get("line", 1),
                "doc": s.get("doc", "")
            })

        nodes_data.append({
            "id": f_path,
            "label": Path(f_path).name,
            "folder": folder,
            "folder_path": parent_str,
            "language": lang,
            "lang_name": style["name"],
            "summary": node.get("summary", ""),
            "symbols_count": sym_count,
            "symbols": sym_list,
            "is_god": is_god,
            "is_test": is_test,
            "in_degree": in_degree,
            "out_degree": out_degree,
            "is_isolated": is_isolated,
            "category": category,
            "color": color,
            "border_color": border_color,
            "radius": radius,
            "exports": node.get("exports", [])
        })

    links_data = []
    for edge in graph_dict["edges"]:
        src = edge["source"]
        tgt = edge["target"]
        if src in node_id_to_idx and tgt in node_id_to_idx:
            links_data.append({
                "source": node_id_to_idx[src],
                "target": node_id_to_idx[tgt],
                "src_id": src,
                "tgt_id": tgt
            })

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>ReduceToken - Interactive Knowledge Graph (Standalone)</title>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      background: #090d16;
      color: #f1f5f9;
      height: 100vh;
      overflow: hidden;
      display: flex;
      flex-direction: column;
      user-select: none;
    }}
    header {{
      background: #0f172a;
      border-bottom: 1px solid #1e293b;
      padding: 10px 18px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 10px;
      z-index: 20;
    }}
    .logo {{
      display: flex;
      align-items: center;
      gap: 8px;
      font-weight: 700;
      font-size: 15px;
      color: #38bdf8;
    }}
    .badge {{
      background: #1e293b;
      border: 1px solid #334155;
      padding: 3px 8px;
      border-radius: 9999px;
      font-size: 11px;
      color: #94a3b8;
      font-weight: 500;
    }}
    .toolbar {{
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }}
    .search-wrap {{
      position: relative;
      display: flex;
      align-items: center;
      gap: 4px;
    }}
    input[type="text"] {{
      background: #1e293b;
      border: 1px solid #334155;
      color: #f8fafc;
      padding: 5px 10px;
      border-radius: 6px;
      font-size: 12px;
      width: 190px;
      outline: none;
    }}
    input[type="text"]:focus {{
      border-color: #38bdf8;
    }}
    #search-count {{
      font-size: 11px;
      color: #38bdf8;
      font-family: ui-monospace, monospace;
      min-width: 34px;
      text-align: center;
      display: none;
    }}
    select, button {{
      background: #1e293b;
      color: #f1f5f9;
      border: 1px solid #334155;
      padding: 5px 10px;
      border-radius: 6px;
      cursor: pointer;
      font-size: 12px;
      font-weight: 500;
      outline: none;
      transition: all 0.15s;
    }}
    button:hover, select:hover {{
      background: #334155;
      border-color: #38bdf8;
    }}
    button:disabled {{
      opacity: 0.45;
      cursor: not-allowed;
    }}
    .btn-active {{
      background: #0284c7 !important;
      border-color: #38bdf8 !important;
      color: #ffffff !important;
    }}
    .filter-toggle {{
      display: flex;
      align-items: center;
      gap: 5px;
      font-size: 12px;
      color: #cbd5e1;
      cursor: pointer;
      background: #1e293b;
      border: 1px solid #334155;
      padding: 4px 8px;
      border-radius: 6px;
    }}
    .filter-toggle input {{
      cursor: pointer;
    }}
    .slider-control {{
      display: flex;
      align-items: center;
      gap: 6px;
      font-size: 11px;
      color: #94a3b8;
    }}
    .slider-control input[type="range"] {{
      width: 80px;
      cursor: pointer;
    }}
    #canvas-container {{
      flex: 1;
      position: relative;
      overflow: hidden;
      cursor: grab;
    }}
    #canvas-container:active {{
      cursor: grabbing;
    }}
    #graph-canvas {{
      display: block;
      width: 100%;
      height: 100%;
    }}
    #minimap-canvas {{
      display: block;
      width: 170px;
      height: 110px;
    }}
    #sidebar {{
      position: absolute;
      top: 0;
      right: 0;
      width: 370px;
      height: 100%;
      background: rgba(15, 23, 42, 0.96);
      backdrop-filter: blur(12px);
      border-left: 1px solid #1e293b;
      padding: 18px;
      overflow-y: auto;
      display: none;
      z-index: 30;
      box-shadow: -8px 0 25px rgba(0,0,0,0.5);
      user-select: text;
    }}
    .sidebar-header {{
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 8px;
      margin-bottom: 12px;
      padding-bottom: 10px;
      border-bottom: 1px solid #334155;
    }}
    .sidebar-actions {{
      display: flex;
      gap: 4px;
      flex-shrink: 0;
    }}
    .node-title {{
      font-size: 14px;
      font-weight: 700;
      color: #38bdf8;
      word-break: break-all;
      font-family: ui-monospace, monospace;
    }}
    .sec-title {{
      font-size: 11px;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: #94a3b8;
      margin: 14px 0 6px 0;
      font-weight: 700;
    }}
    .item-card {{
      background: #1e293b;
      padding: 6px 10px;
      border-radius: 5px;
      margin-bottom: 5px;
      font-size: 12px;
      cursor: pointer;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      transition: background 0.15s;
    }}
    .item-card:hover {{
      background: #334155;
      color: #38bdf8;
    }}
    .tag {{
      display: inline-block;
      padding: 2px 6px;
      background: #1e293b;
      border-radius: 4px;
      font-size: 11px;
      margin: 2px 3px 2px 0;
      color: #cbd5e1;
    }}
    .god-badge {{
      background: #78350f;
      color: #fde68a;
      border: 1px solid #d97706;
      font-weight: 700;
      padding: 2px 6px;
      border-radius: 4px;
      font-size: 11px;
    }}
    .legend {{
      position: absolute;
      bottom: 16px;
      left: 16px;
      background: rgba(15, 23, 42, 0.9);
      backdrop-filter: blur(8px);
      border: 1px solid #334155;
      padding: 8px 12px;
      border-radius: 8px;
      font-size: 11px;
      display: flex;
      flex-wrap: wrap;
      max-width: calc(100% - 240px);
      gap: 8px 12px;
      z-index: 10;
      pointer-events: none;
    }}
    .legend-item {{
      display: flex;
      align-items: center;
      gap: 5px;
      white-space: nowrap;
    }}
    .dot {{
      width: 9px;
      height: 9px;
      border-radius: 50%;
    }}
    .edge-swatch {{
      width: 14px;
      height: 2px;
      border-radius: 1px;
    }}
    #canvas-controls {{
      position: absolute;
      bottom: 16px;
      right: 16px;
      display: flex;
      gap: 6px;
      z-index: 15;
      background: rgba(15, 23, 42, 0.9);
      backdrop-filter: blur(8px);
      border: 1px solid #334155;
      padding: 6px;
      border-radius: 8px;
      transition: right 0.15s ease;
    }}
    #canvas-controls button {{
      padding: 4px 9px;
      font-size: 12px;
    }}
    #tooltip {{
      position: absolute;
      background: rgba(15, 23, 42, 0.96);
      border: 1px solid #38bdf8;
      padding: 6px 10px;
      border-radius: 6px;
      font-size: 11px;
      pointer-events: none;
      display: none;
      z-index: 40;
      white-space: nowrap;
      box-shadow: 0 4px 16px rgba(0, 0, 0, 0.5);
    }}
    #shortcuts-modal {{
      position: absolute;
      top: 50%;
      left: 50%;
      transform: translate(-50%, -50%);
      background: rgba(15, 23, 42, 0.98);
      border: 1px solid #334155;
      box-shadow: 0 10px 40px rgba(0,0,0,0.7);
      border-radius: 10px;
      padding: 18px 22px;
      width: 370px;
      display: none;
      z-index: 50;
      backdrop-filter: blur(16px);
    }}
    .modal-header {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 12px;
      padding-bottom: 8px;
      border-bottom: 1px solid #334155;
      font-weight: 700;
      color: #38bdf8;
      font-size: 14px;
    }}
    .shortcut-row {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 7px 0;
      border-bottom: 1px solid #1e293b;
      font-size: 12px;
    }}
    .kbd {{
      background: #1e293b;
      color: #38bdf8;
      font-family: ui-monospace, monospace;
      padding: 2px 7px;
      border-radius: 4px;
      font-size: 11px;
      font-weight: 600;
      border: 1px solid #475569;
    }}
    header {{
      flex-wrap: nowrap;
      padding: 8px 14px;
    }}
    .toolbar {{
      flex-wrap: nowrap;
      gap: 6px;
    }}
    #control-panel {{
      position: absolute;
      top: 0;
      left: 0;
      width: 248px;
      height: 100%;
      background: rgba(15, 23, 42, 0.95);
      backdrop-filter: blur(12px);
      border-right: 1px solid #1e293b;
      padding: 14px;
      overflow-y: auto;
      z-index: 25;
      transition: transform 0.18s ease;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }}
    #control-panel.collapsed {{
      transform: translateX(-100%);
    }}
    .panel-group {{
      display: flex;
      flex-direction: column;
      gap: 6px;
      padding-bottom: 10px;
      border-bottom: 1px solid #1e293b;
    }}
    .panel-title {{
      font-size: 10px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: #64748b;
    }}
    .panel-row {{
      display: flex;
      align-items: center;
      gap: 6px;
    }}
    #control-panel select, #control-panel button {{
      width: 100%;
      text-align: left;
    }}
    .legend {{
      left: 264px;
      transition: left 0.18s ease;
    }}
    .legend.panel-closed {{
      left: 16px;
    }}
  </style>
</head>
<body>
  <header>
    <div class="logo">
      <button id="toggle-panel-btn" onclick="toggleControlPanel()" title="Toggle Controls Panel (b)">☰ Controls</button>
      <span>⚡ ReduceToken Graph</span>
      <span class="badge" id="visible-stats">{len(nodes_data)} Nodes • {len(links_data)} Edges</span>
    </div>
    <div class="toolbar">
      <div class="search-wrap">
        <input type="text" id="search-box" placeholder="Search file or symbol... (/)" oninput="handleSearch(event)" onkeydown="handleSearchKey(event)">
        <span id="search-count"></span>
        <button id="search-next-btn" onclick="stepSearchMatch(1)" title="Next match (Enter)" style="display:none; padding:4px 7px;">›</button>
      </div>

      <select id="layout-mode" onchange="changeLayoutMode()" title="Graph layout mode">
        <option value="flow" selected>Flow (Layers)</option>
        <option value="folder">Folder Grid</option>
        <option value="force">Force</option>
      </select>

      <button onclick="relayoutGraph()" title="Re-arrange all nodes cleanly">Re-layout</button>

      <select id="export-select" onchange="handleExport(this)" title="Export current graph">
        <option value="">Export...</option>
        <option value="png">PNG Image</option>
        <option value="svg">SVG Vector</option>
        <option value="mermaid">Mermaid (.mmd)</option>
      </select>

      <button onclick="toggleShortcutsModal()" title="Keyboard Shortcuts (?)">⌨ Shortcuts</button>
    </div>
  </header>

  <div id="canvas-container">
    <aside id="control-panel">
      <div class="panel-group">
        <div class="panel-title">View & Focus</div>
        <select id="focus-mode" onchange="updateFocusMode(this.value)" title="Isolate 1-hop or 2-hop neighborhood of selected node">
          <option value="0">Focus: Off</option>
          <option value="1">Focus: 1-Hop</option>
          <option value="2">Focus: 2-Hop</option>
        </select>
        <label class="filter-toggle" title="Dim background edges unless hovering or selecting a node">
          <input type="checkbox" id="edge-declutter" onchange="toggleEdgeDeclutter()" checked>
          Declutter Edges
        </label>
        <label class="filter-toggle" title="Hide files with 0 dependencies and 0 callers (i)">
          <input type="checkbox" id="hide-isolated" onchange="updateFilters()" checked>
          Hide Isolated
        </label>
        <label class="filter-toggle" title="Group and enclose files inside their folder regions (c)">
          <input type="checkbox" id="group-folders" onchange="toggleFolderGrouping()">
          📁 Group Folders
        </label>
      </div>

      <div class="panel-group">
        <div class="panel-title">Filters</div>
        <select id="category-filter" onchange="updateFilters()">
          <option value="all">All File Types</option>
          <option value="god">★ God Nodes Only</option>
          <option value="test">Tests Only</option>
          <option value="code">All Code Files</option>
          <option value="meta">Docs & Config</option>
          <optgroup id="lang-optgroup" label="By Language">
          </optgroup>
        </select>
        <select id="conn-filter" onchange="updateFilters()">
          <option value="all">All Connections</option>
          <option value="callers">Has Callers</option>
          <option value="deps">Has Dependencies</option>
          <option value="cross">Cross-Folder Edges</option>
        </select>
      </div>

      <div class="panel-group">
        <div class="panel-title">Spacing</div>
        <div class="slider-control" title="Adjust minimum clearance distance between nodes">
          <span>Space</span>
          <input type="range" id="spacing-slider" min="30" max="240" value="90" oninput="updateSpacing(this.value)" style="flex:1;">
        </div>
        <button id="physics-btn" onclick="togglePhysics()" title="Physics simulation (Force mode only - Space)" style="display:none; text-align:center;">Pause</button>
      </div>

      <div class="panel-group" style="border-bottom:none;">
        <div class="panel-title">Path Finder (A → B)</div>
        <select id="path-from" onchange="onPathSelectChange('from')" title="Path Finder: Source file"><option value="">From...</option></select>
        <select id="path-to" onchange="onPathSelectChange('to')" title="Path Finder: Target file"><option value="">To...</option></select>
        <div class="panel-row">
          <button onclick="runPathFinder()" style="text-align:center;">Find Path</button>
          <button onclick="clearPathFinder()" style="text-align:center; width:64px;">Clear</button>
        </div>
        <span id="path-status" style="font-size:11px; color:#94a3b8;"></span>
      </div>
    </aside>

    <canvas id="graph-canvas"></canvas>
    <canvas id="minimap-canvas" width="170" height="110" style="position:absolute; right:16px; bottom:56px; background:rgba(15,23,42,0.88); border:1px solid #334155; border-radius:8px; cursor:crosshair; z-index:15;"></canvas>
    <div id="tooltip"></div>

    <div id="canvas-controls">
      <button onclick="zoomBy(1.2)" title="Zoom In (+)">+</button>
      <button onclick="zoomBy(0.83)" title="Zoom Out (-)">−</button>
      <button onclick="resetCamera()" title="Fit View (r)">⌖ Fit</button>
      <button id="collapse-all-btn" onclick="toggleCollapseAll()" title="Collapse / Expand all folders">⊟ Collapse</button>
    </div>

    <div id="shortcuts-modal">
      <div class="modal-header">
        <span>⌨ Keyboard Shortcuts</span>
        <button onclick="toggleShortcutsModal()" style="padding: 2px 7px;">✕</button>
      </div>
      <div class="shortcut-row">
        <span>Close Panel / Modal / Deselect</span>
        <span class="kbd">Esc</span>
      </div>
      <div class="shortcut-row">
        <span>Focus Search Box</span>
        <div><span class="kbd">/</span> <span style="color:#64748b;">or</span> <span class="kbd">f</span></div>
      </div>
      <div class="shortcut-row">
        <span>Cycle Search Matches</span>
        <span class="kbd">Enter</span>
      </div>
      <div class="shortcut-row">
        <span>Pause / Resume Physics (Free Mode)</span>
        <span class="kbd">Space</span>
      </div>
      <div class="shortcut-row">
        <span>Fit Camera View</span>
        <span class="kbd">r</span>
      </div>
      <div class="shortcut-row">
        <span>Zoom In / Out</span>
        <div><span class="kbd">+</span> <span class="kbd">-</span></div>
      </div>
      <div class="shortcut-row">
        <span>Toggle Folder Regions (Clusters)</span>
        <span class="kbd">c</span>
      </div>
      <div class="shortcut-row">
        <span>Collapse / Expand Folder</span>
        <span class="kbd">Dbl-Click</span>
      </div>
      <div class="shortcut-row">
        <span>Toggle Hide Isolated Files</span>
        <span class="kbd">i</span>
      </div>
      <div class="shortcut-row">
        <span>Toggle God Nodes Filter</span>
        <span class="kbd">g</span>
      </div>
      <div class="shortcut-row">
        <span>Toggle Shortcuts Help</span>
        <span class="kbd">?</span>
      </div>
    </div>

    <div id="sidebar">
      <div class="sidebar-header">
        <div>
          <div id="side-title" class="node-title">File</div>
          <div id="side-badge" style="margin-top: 4px;"></div>
        </div>
        <div class="sidebar-actions">
          <button id="copy-path-btn" onclick="copySelectedPath()" title="Copy file path" style="padding: 2px 7px;">📋</button>
          <button onclick="closeSidebar()" style="padding: 2px 7px;">✕</button>
        </div>
      </div>

      <div id="side-summary" style="font-size: 12px; color: #94a3b8; font-style: italic; margin-bottom: 10px;"></div>
      <div class="panel-row" style="margin-bottom: 12px;">
        <button id="side-focus-0" onclick="updateFocusMode(0)" style="padding:3px 8px; font-size:11px;">Focus Off</button>
        <button id="side-focus-1" onclick="updateFocusMode(1)" style="padding:3px 8px; font-size:11px;">1-Hop</button>
        <button id="side-focus-2" onclick="updateFocusMode(2)" style="padding:3px 8px; font-size:11px;">2-Hop</button>
      </div>

      <div class="sec-title">Centrality Metrics</div>
      <div id="side-metrics" style="font-size: 12px; line-height: 1.6;"></div>

      <div class="sec-title">Incoming Callers (<span id="side-callers-cnt">0</span>)</div>
      <div id="side-callers"></div>

      <div class="sec-title">Outgoing Dependencies (<span id="side-deps-cnt">0</span>)</div>
      <div id="side-deps"></div>

      <div class="sec-title">Defined Symbols (<span id="side-syms-cnt">0</span>)</div>
      <div id="side-symbols" style="max-height: 240px; overflow-y: auto;"></div>
    </div>

    <div class="legend" id="legend"></div>
  </div>

  <script>
    const allNodes = {_safe_json_for_html(nodes_data)};
    const allLinks = {_safe_json_for_html(links_data)};
    const languageStyles = {_safe_json_for_html(LANGUAGE_STYLES)};
    const presentLangs = {_safe_json_for_html(present_langs)};

    const nodeById = new Map();
    allNodes.forEach(n => {{
      n.x = 0;
      n.y = 0;
      n.vx = 0;
      n.vy = 0;
      nodeById.set(n.id, n);
    }});

    const canvas = document.getElementById('graph-canvas');
    const ctx = canvas.getContext('2d');
    const container = document.getElementById('canvas-container');
    const tooltip = document.getElementById('tooltip');
    const sidebarEl = document.getElementById('sidebar');
    const modalEl = document.getElementById('shortcuts-modal');

    let width = 0, height = 0;
    let cameraX = 0, cameraY = 0, zoom = 1.0;
    let isDragging = false, dragStart = {{ x: 0, y: 0 }};
    let draggedNode = null;
    let dragStartScreen = {{ x: 0, y: 0 }};
    let pointerMoved = false;
    let selectedNode = null;
    let hoveredNode = null;
    let physicsRunning = true;
    let physicsSettled = false;
    let renderRequested = false;

    // Filters & Clearance Spacing
    let layoutMode = "flow";
    let groupFolders = false;
    let hideIsolated = true;
    let focusHops = 0;
    let edgeDeclutter = true;
    let selectedCategory = "all";
    let selectedConn = "all";
    let nodeClearance = 90;

    // Path Finder State
    let activePathNodes = null;
    let activePathEdges = null;

    // Search State
    let searchMatches = [];
    let searchMatchSet = new Set();
    let searchMatchIdx = -1;

    // Filtered lists
    let activeNodes = [];
    let activeLinks = [];
    let activeFolders = [];
    let folderAnchors = {{}};
    let folderIndexMap = {{}};
    let folderBoxes = {{}};
    let manualFolders = new Set();
    let collapsedFolders = new Set();

    // Folder Dragging State
    let draggedFolder = null;
    let hoveredFolder = null;
    let dragFolderStartWorld = {{ x: 0, y: 0 }};
    let dragFolderInitialOffsets = [];
    let dragFolderInitialAnchor = {{ x: 0, y: 0 }};

    const FOLDER_STYLES = [
      {{ stroke: "rgba(56, 189, 248, 0.45)", fill: "rgba(56, 189, 248, 0.04)", text: "#38bdf8" }},
      {{ stroke: "rgba(167, 139, 250, 0.45)", fill: "rgba(167, 139, 250, 0.04)", text: "#a78bfa" }},
      {{ stroke: "rgba(52, 211, 153, 0.45)", fill: "rgba(52, 211, 153, 0.04)", text: "#34d399" }},
      {{ stroke: "rgba(251, 146, 60, 0.45)", fill: "rgba(251, 146, 60, 0.04)", text: "#fb923c" }},
      {{ stroke: "rgba(244, 114, 182, 0.45)", fill: "rgba(244, 114, 182, 0.04)", text: "#f472b6" }},
      {{ stroke: "rgba(45, 212, 191, 0.45)", fill: "rgba(45, 212, 191, 0.04)", text: "#2dd4bf" }},
      {{ stroke: "rgba(250, 204, 21, 0.45)", fill: "rgba(250, 204, 21, 0.04)", text: "#facc15" }},
      {{ stroke: "rgba(148, 163, 184, 0.45)", fill: "rgba(148, 163, 184, 0.04)", text: "#94a3b8" }}
    ];

    function escapeHtml(str) {{
      return String(str ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
    }}

    function scheduleRender() {{
      if (!renderRequested) {{
        renderRequested = true;
        requestAnimationFrame(render);
      }}
    }}

    function getFolderGridMetrics(count, isCollapsed) {{
      if (isCollapsed) {{
        return {{ cols: 1, rows: 1, gapX: 0, gapY: 0, width: 210, height: 68 }};
      }}
      let cols = 1;
      if (count >= 16) cols = 5;
      else if (count >= 10) cols = 4;
      else if (count >= 5) cols = 3;
      else if (count >= 2) cols = 2;

      const rows = Math.ceil(count / cols);
      const gapX = Math.max(160, nodeClearance * 1.5);
      const gapY = Math.max(95, nodeClearance * 0.95);
      const padX = 55 + (nodeClearance * 0.15);
      const padY = 48 + (nodeClearance * 0.15);
      const width = Math.max(190, (cols - 1) * gapX + padX * 2);
      const height = Math.max(115, (rows - 1) * gapY + padY * 2 + 18);
      return {{ cols, rows, gapX, gapY, width, height }};
    }}

    function layoutFolderNodes(f) {{
      const fNodes = activeNodes.filter(n => n.folder === f);
      if (fNodes.length === 0) return;

      // God nodes first, then alphabetical for neat organization
      fNodes.sort((a, b) => {{
        if (a.is_god && !b.is_god) return -1;
        if (!a.is_god && b.is_god) return 1;
        return a.label.localeCompare(b.label);
      }});

      const count = fNodes.length;
      const metrics = getFolderGridMetrics(count, false);
      const anchor = folderAnchors[f] || {{ x: 0, y: 0 }};

      for (let i = 0; i < count; i++) {{
        const c = i % metrics.cols;
        const r = Math.floor(i / metrics.cols);
        const offsetX = (c - (metrics.cols - 1) / 2) * metrics.gapX;
        const offsetY = (r - (metrics.rows - 1) / 2) * metrics.gapY + 18;
        fNodes[i].x = anchor.x + offsetX;
        fNodes[i].y = anchor.y + offsetY;
        fNodes[i].vx = 0;
        fNodes[i].vy = 0;
      }}
    }}

    function recalculateFolderAnchors(forceReset = false) {{
      activeFolders = [...new Set(activeNodes.map(n => n.folder))].sort();
      folderIndexMap = {{}};
      activeFolders.forEach((f, idx) => {{
        folderIndexMap[f] = idx;
      }});

      const oldAnchors = forceReset ? {{}} : {{ ...folderAnchors }};
      folderAnchors = {{}};

      if (activeFolders.length === 0) return;
      if (activeFolders.length === 1) {{
        const f = activeFolders[0];
        folderAnchors[f] = oldAnchors[f] || {{ x: 0, y: 0 }};
        return;
      }}

      // Separate preserved manual anchors from folders needing collision-free 2D shelf packing
      const folderMeta = activeFolders.map(f => {{
        const fNodes = activeNodes.filter(n => n.folder === f);
        const m = getFolderGridMetrics(fNodes.length, collapsedFolders.has(f));
        const hasGod = fNodes.some(n => n.is_god);
        return {{ folder: f, w: m.width, h: m.height, count: fNodes.length, hasGod }};
      }});

      const toPack = [];
      folderMeta.forEach(item => {{
        if (!forceReset && oldAnchors[item.folder]) {{
          folderAnchors[item.folder] = oldAnchors[item.folder];
        }} else {{
          toPack.push(item);
        }}
      }});

      if (toPack.length === 0) return;

      // Sort larger/god-node folders first for balanced shelf packing
      toPack.sort((a, b) => {{
        if (a.hasGod !== b.hasGod) return a.hasGod ? -1 : 1;
        return (b.w * b.h) - (a.w * a.h);
      }});

      const margin = 80 + (nodeClearance * 0.45);
      const totalArea = toPack.reduce((sum, item) => sum + (item.w + margin) * (item.h + margin), 0);
      const targetRowWidth = Math.max(900, Math.sqrt(totalArea) * 1.35);

      let cursorX = 0;
      let cursorY = 0;
      let rowHeight = 0;
      const placements = [];

      toPack.forEach(item => {{
        if (cursorX > 0 && cursorX + item.w > targetRowWidth) {{
          cursorX = 0;
          cursorY += rowHeight + margin;
          rowHeight = 0;
        }}
        placements.push({{
          folder: item.folder,
          cx: cursorX + item.w / 2,
          cy: cursorY + item.h / 2,
          w: item.w,
          h: item.h
        }});
        cursorX += item.w + margin;
        if (item.h > rowHeight) rowHeight = item.h;
      }});

      // Center packed layout around (0, 0)
      let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
      placements.forEach(p => {{
        minX = Math.min(minX, p.cx - p.w / 2);
        minY = Math.min(minY, p.cy - p.h / 2);
        maxX = Math.max(maxX, p.cx + p.w / 2);
        maxY = Math.max(maxY, p.cy + p.h / 2);
      }});
      const offsetX = (minX + maxX) / 2;
      const offsetY = (minY + maxY) / 2;

      placements.forEach(p => {{
        folderAnchors[p.folder] = {{
          x: p.cx - offsetX,
          y: p.cy - offsetY
        }};
      }});
    }}

    function resize() {{
      width = container.clientWidth;
      height = container.clientHeight;
      const dpr = window.devicePixelRatio || 1;
      canvas.width = Math.max(1, Math.floor(width * dpr));
      canvas.height = Math.max(1, Math.floor(height * dpr));
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      scheduleRender();
    }}
    window.addEventListener('resize', resize);
    resize();

    function initLanguageOptions() {{
      const optGroup = document.getElementById('lang-optgroup');
      if (!optGroup) return;
      optGroup.innerHTML = '';
      for (const [lang, count] of Object.entries(presentLangs)) {{
        const info = languageStyles[lang] || {{ name: lang }};
        const opt = document.createElement('option');
        opt.value = "lang:" + lang;
        opt.textContent = `${{info.name}} (${{count}})`;
        optGroup.appendChild(opt);
      }}
    }}

    function buildLegend() {{
      const legendDiv = document.getElementById('legend');
      if (!legendDiv) return;
      let html = `<div class="legend-item"><span class="dot" style="background:#f59e0b;"></span> God Node</div>`;
      const visibleLangCounts = {{}};
      let hasTests = false;
      activeNodes.forEach(n => {{
        if (n.is_test) {{
          hasTests = true;
        }} else if (!n.is_god) {{
          visibleLangCounts[n.language] = (visibleLangCounts[n.language] || 0) + 1;
        }}
      }});
      for (const [lang] of Object.entries(visibleLangCounts)) {{
        const info = languageStyles[lang] || {{ name: lang, color: "#64748b" }};
        html += `<div class="legend-item"><span class="dot" style="background:${{info.color}};"></span> ${{escapeHtml(info.name)}}</div>`;
      }}
      if (hasTests) {{
        html += `<div class="legend-item"><span class="dot" style="background:#8b5cf6;"></span> Tests</div>`;
      }}
      html += `<div class="legend-item"><span class="edge-swatch" style="background:#f43f5e;"></span> Outbound</div>`;
      html += `<div class="legend-item"><span class="edge-swatch" style="background:#10b981;"></span> Inbound</div>`;
      legendDiv.innerHTML = html;
    }}

    function computeFlowLayout() {{
      if (activeNodes.length === 0) return;
      const outMap = new Map();
      const inDeg = new Map();
      activeNodes.forEach(n => {{
        outMap.set(n.id, []);
        inDeg.set(n.id, 0);
      }});
      activeLinks.forEach(l => {{
        if (outMap.has(l.src_id) && outMap.has(l.tgt_id) && l.src_id !== l.tgt_id) {{
          outMap.get(l.src_id).push(l.tgt_id);
          inDeg.set(l.tgt_id, (inDeg.get(l.tgt_id) || 0) + 1);
        }}
      }});

      // DFS cycle detection to ignore back-edges during topological layering
      const state = new Map(); // 0=unvisited, 1=visiting, 2=done
      const dagOut = new Map();
      const dagInDeg = new Map();
      activeNodes.forEach(n => {{
        state.set(n.id, 0);
        dagOut.set(n.id, []);
        dagInDeg.set(n.id, 0);
      }});

      function dfs(u) {{
        state.set(u, 1);
        const neighbors = outMap.get(u) || [];
        for (let i = 0; i < neighbors.length; i++) {{
          const v = neighbors[i];
          if (state.get(v) === 1) continue; // skip back-edge
          dagOut.get(u).push(v);
          dagInDeg.set(v, (dagInDeg.get(v) || 0) + 1);
          if (state.get(v) === 0) dfs(v);
        }}
        state.set(u, 2);
      }}
      activeNodes.forEach(n => {{
        if (state.get(n.id) === 0) dfs(n.id);
      }});

      // Longest-path rank from Entry nodes
      const rank = new Map();
      const q = [];
      activeNodes.forEach(n => {{
        rank.set(n.id, 0);
        if ((dagInDeg.get(n.id) || 0) === 0) q.push(n.id);
      }});
      let head = 0;
      const remIn = new Map(dagInDeg);
      while (head < q.length) {{
        const u = q[head++];
        const r = rank.get(u) || 0;
        const nexts = dagOut.get(u) || [];
        for (let i = 0; i < nexts.length; i++) {{
          const v = nexts[i];
          if (r + 1 > (rank.get(v) || 0)) rank.set(v, r + 1);
          const left = (remIn.get(v) || 1) - 1;
          remIn.set(v, left);
          if (left === 0) q.push(v);
        }}
      }}

      const layers = new Map();
      activeNodes.forEach(n => {{
        const r = rank.get(n.id) || 0;
        if (!layers.has(r)) layers.set(r, []);
        layers.get(r).push(n);
      }});
      const sortedRanks = Array.from(layers.keys()).sort((a, b) => a - b);
      const gapX = Math.max(210, nodeClearance * 2.1);
      const gapY = Math.max(85, nodeClearance * 0.9);
      const totalWidth = Math.max(0, (sortedRanks.length - 1) * gapX);

      sortedRanks.forEach((r, colIdx) => {{
        const layerNodes = layers.get(r);
        layerNodes.sort((a, b) => {{
          if (a.is_god !== b.is_god) return a.is_god ? -1 : 1;
          return a.label.localeCompare(b.label);
        }});
        const colHeight = Math.max(0, (layerNodes.length - 1) * gapY);
        const x = (colIdx * gapX) - totalWidth / 2;
        layerNodes.forEach((n, rowIdx) => {{
          n.x = x;
          n.y = (rowIdx * gapY) - colHeight / 2;
          n.vx = 0;
          n.vy = 0;
        }});
      }});
      physicsSettled = true;
    }}

    function getFocusSet(rootId, hops) {{
      const visited = new Set([rootId]);
      if (hops <= 0) return visited;
      let frontier = [rootId];
      for (let h = 0; h < hops; h++) {{
        const next = [];
        activeLinks.forEach(l => {{
          if (frontier.includes(l.src_id) && !visited.has(l.tgt_id)) {{
            visited.add(l.tgt_id);
            next.push(l.tgt_id);
          }}
          if (frontier.includes(l.tgt_id) && !visited.has(l.src_id)) {{
            visited.add(l.src_id);
            next.push(l.src_id);
          }}
        }});
        frontier = next;
      }}
      return visited;
    }}

    function updateFocusMode(val) {{
      const sel = document.getElementById('focus-mode');
      const parsed = (val !== undefined) ? parseInt(val, 10) : (sel ? parseInt(sel.value, 10) : 0);
      focusHops = isNaN(parsed) ? 0 : parsed;
      if (sel) sel.value = String(focusHops);
      [0, 1, 2].forEach(h => {{
        const btn = document.getElementById(`side-focus-${{h}}`);
        if (btn) btn.classList.toggle('btn-active', focusHops === h);
      }});
      scheduleRender();
    }}

    function toggleControlPanel(forceState) {{
      const panel = document.getElementById('control-panel');
      const legend = document.getElementById('legend');
      const btn = document.getElementById('toggle-panel-btn');
      if (!panel) return;
      const shouldCollapse = (forceState !== undefined) ? !forceState : !panel.classList.contains('collapsed');
      panel.classList.toggle('collapsed', shouldCollapse);
      if (legend) legend.classList.toggle('panel-closed', shouldCollapse);
      if (btn) btn.classList.toggle('btn-active', !shouldCollapse);
    }}

    function clearPathFinder() {{
      const fromSel = document.getElementById('path-from');
      const toSel = document.getElementById('path-to');
      if (fromSel) fromSel.value = '';
      if (toSel) toSel.value = '';
      populatePathSelectors();
      runPathFinder();
    }}

    function toggleEdgeDeclutter() {{
      const chk = document.getElementById('edge-declutter');
      edgeDeclutter = chk ? chk.checked : true;
      scheduleRender();
    }}

    function changeLayoutMode() {{
      const sel = document.getElementById('layout-mode');
      layoutMode = sel ? sel.value : "flow";
      groupFolders = (layoutMode === "folder");
      const chk = document.getElementById('group-folders');
      if (chk) chk.checked = groupFolders;
      relayoutGraph();
    }}

    function updatePhysicsButtonState() {{
      const btn = document.getElementById('physics-btn');
      if (!btn) return;
      if (layoutMode === "flow" || layoutMode === "folder") {{
        btn.style.display = 'none';
        btn.disabled = true;
      }} else {{
        btn.style.display = 'block';
        btn.disabled = false;
        btn.textContent = physicsRunning ? 'Pause Physics' : 'Resume Physics';
        btn.classList.toggle('btn-active', !physicsRunning);
      }}
    }}

    function updateCollapseButtonState() {{
      const btn = document.getElementById('collapse-all-btn');
      if (!btn) return;
      btn.style.display = groupFolders ? 'inline-block' : 'none';
      const allCollapsed = activeFolders.length > 0 && activeFolders.every(f => collapsedFolders.has(f));
      btn.textContent = allCollapsed ? '⊞ Expand' : '⊟ Collapse';
    }}

    function updateFilters() {{
      hideIsolated = document.getElementById('hide-isolated').checked;
      selectedCategory = document.getElementById('category-filter').value;
      selectedConn = document.getElementById('conn-filter').value;

      activeNodes = allNodes.filter(n => {{
        if (hideIsolated && n.is_isolated) return false;
        if (selectedCategory === "god" && !n.is_god) return false;
        if (selectedCategory === "test" && !n.is_test) return false;
        if (selectedCategory === "code" && n.category !== "code") return false;
        if (selectedCategory === "meta" && n.category !== "meta") return false;
        if (selectedCategory.startsWith("lang:")) {{
          const tLang = selectedCategory.slice(5);
          if (n.language !== tLang) return false;
        }}
        if (selectedConn === "callers" && n.in_degree === 0) return false;
        if (selectedConn === "deps" && n.out_degree === 0) return false;
        return true;
      }});

      const activeSet = new Set(activeNodes.map(n => n.id));
      activeLinks = allLinks.filter(l => {{
        if (!activeSet.has(l.src_id) || !activeSet.has(l.tgt_id)) return false;
        if (selectedConn === "cross") {{
          const a = nodeById.get(l.src_id);
          const b = nodeById.get(l.tgt_id);
          return a && b && a.folder !== b.folder;
        }}
        return true;
      }});

      if (selectedConn === "cross") {{
        const crossNodeIds = new Set();
        activeLinks.forEach(l => {{
          crossNodeIds.add(l.src_id);
          crossNodeIds.add(l.tgt_id);
        }});
        activeNodes = activeNodes.filter(n => crossNodeIds.has(n.id));
      }}

      if (layoutMode === "flow") {{
        computeFlowLayout();
      }} else if (groupFolders) {{
        recalculateFolderAnchors(false);
        activeFolders.forEach(f => {{
          if (!manualFolders.has(f)) {{
            layoutFolderNodes(f);
          }}
        }});
      }} else {{
        physicsSettled = false;
      }}

      if (selectedNode && !activeSet.has(selectedNode.id)) {{
        closeSidebar();
      }}
      refreshSearchMatches(false);
      populatePathSelectors();
      buildLegend();
      updateCollapseButtonState();
      updatePhysicsButtonState();
      document.getElementById('visible-stats').textContent = `${{activeNodes.length}} Nodes • ${{activeLinks.length}} Edges`;
      scheduleRender();
    }}

    function relayoutGraph() {{
      manualFolders.clear();
      if (layoutMode === "flow") {{
        computeFlowLayout();
      }} else if (groupFolders) {{
        recalculateFolderAnchors(true);
        activeFolders.forEach(f => layoutFolderNodes(f));
      }} else {{
        activeNodes.forEach(n => {{
          n.vx = (Math.random() - 0.5) * 3;
          n.vy = (Math.random() - 0.5) * 3;
        }});
        physicsSettled = false;
      }}
      resetCamera();
      scheduleRender();
    }}

    function toggleFolderGrouping() {{
      groupFolders = document.getElementById('group-folders').checked;
      layoutMode = groupFolders ? "folder" : "flow";
      const lm = document.getElementById('layout-mode');
      if (lm) lm.value = layoutMode;
      relayoutGraph();
      updatePhysicsButtonState();
      updateCollapseButtonState();
    }}

    function toggleCollapseAll() {{
      if (!groupFolders) return;
      const allCollapsed = activeFolders.length > 0 && activeFolders.every(f => collapsedFolders.has(f));
      if (allCollapsed) {{
        collapsedFolders.clear();
      }} else {{
        activeFolders.forEach(f => collapsedFolders.add(f));
      }}
      updateCollapseButtonState();
      scheduleRender();
    }}

    function updateSpacing(val) {{
      nodeClearance = parseFloat(val);
      if (groupFolders) {{
        manualFolders.clear();
        recalculateFolderAnchors(true);
        activeFolders.forEach(f => layoutFolderNodes(f));
      }} else {{
        physicsSettled = false;
      }}
      scheduleRender();
    }}

    // Free-Mode Physics Simulation with Auto-Sleep Convergence
    function stepPhysics() {{
      if (!physicsRunning || groupFolders || physicsSettled) {{
        return false;
      }}

      // 1. Hard clearance separation + repulsion
      for (let i = 0; i < activeNodes.length; i++) {{
        const a = activeNodes[i];
        for (let j = i + 1; j < activeNodes.length; j++) {{
          const b = activeNodes[j];
          const dx = b.x - a.x;
          const dy = b.y - a.y;
          const dist = Math.hypot(dx, dy) || 1;
          const minDist = a.radius + b.radius + nodeClearance;
          if (dist < minDist) {{
            const overlap = minDist - dist;
            const nx = dx / dist;
            const ny = dy / dist;
            a.x -= nx * overlap * 0.5;
            a.y -= ny * overlap * 0.5;
            b.x += nx * overlap * 0.5;
            b.y += ny * overlap * 0.5;
            a.vx *= 0.4;
            a.vy *= 0.4;
            b.vx *= 0.4;
            b.vy *= 0.4;
          }} else if (dist < minDist * 1.5) {{
            const force = (nodeClearance * 18) / (dist * dist + 80);
            const fx = (dx / dist) * force;
            const fy = (dy / dist) * force;
            a.vx -= fx;
            a.vy -= fy;
            b.vx += fx;
            b.vy += fy;
          }}
        }}
      }}

      // 2. Spring attraction along links
      for (let i = 0; i < activeLinks.length; i++) {{
        const l = activeLinks[i];
        const a = nodeById.get(l.src_id);
        const b = nodeById.get(l.tgt_id);
        if (!a || !b) continue;

        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const dist = Math.hypot(dx, dy) || 1;
        const idealSpring = (a.radius + b.radius + nodeClearance) * 1.35;
        const delta = dist - idealSpring;
        const force = Math.max(-2.0, Math.min(2.0, delta * 0.018));
        const fx = (dx / dist) * force;
        const fy = (dy / dist) * force;
        a.vx += fx;
        a.vy += fy;
        b.vx -= fx;
        b.vy -= fy;
      }}

      // 3. Center gravity & high-friction damping
      const damping = 0.56;
      const maxSpeed = 4.0;
      let maxEnergy = 0;

      for (let i = 0; i < activeNodes.length; i++) {{
        const n = activeNodes[i];
        if (n === draggedNode) continue;

        n.vx -= n.x * 0.003;
        n.vy -= n.y * 0.003;

        n.vx *= damping;
        n.vy *= damping;

        const spd = Math.hypot(n.vx, n.vy);
        if (spd > maxSpeed) {{
          n.vx = (n.vx / spd) * maxSpeed;
          n.vy = (n.vy / spd) * maxSpeed;
        }}

        if (Math.abs(n.vx) < 0.015) n.vx = 0;
        if (Math.abs(n.vy) < 0.015) n.vy = 0;

        n.x += n.vx;
        n.y += n.vy;

        const energy = Math.abs(n.vx) + Math.abs(n.vy);
        if (energy > maxEnergy) maxEnergy = energy;
      }}

      if (maxEnergy < 0.04 && !draggedNode) {{
        physicsSettled = true;
        return false;
      }}
      return true;
    }}

    function drawEdgeCurve(ax, ay, bx, by, targetRadius, strokeColor, lineWidth, curveOffset, countBadge) {{
      const dx = bx - ax;
      const dy = by - ay;
      const dist = Math.hypot(dx, dy);
      if (dist < 1) return;

      const nx = -dy / dist;
      const ny = dx / dist;
      const cx = (ax + bx) / 2 + nx * curveOffset;
      const cy = (ay + by) / 2 + ny * curveOffset;

      ctx.strokeStyle = strokeColor;
      ctx.lineWidth = lineWidth / zoom;
      ctx.beginPath();
      ctx.moveTo(ax, ay);
      ctx.quadraticCurveTo(cx, cy, bx, by);
      ctx.stroke();

      // Tangent at end of quadratic curve (from control point to target)
      const tx = bx - cx;
      const ty = by - cy;
      const tLen = Math.hypot(tx, ty) || 1;
      const angle = Math.atan2(ty, tx);
      const arrowDist = targetRadius + 5;
      const arrowX = bx - (tx / tLen) * arrowDist;
      const arrowY = by - (ty / tLen) * arrowDist;
      const arrowLen = 6.5 / zoom;

      ctx.fillStyle = strokeColor;
      ctx.beginPath();
      ctx.moveTo(arrowX, arrowY);
      ctx.lineTo(arrowX - arrowLen * Math.cos(angle - Math.PI / 6), arrowY - arrowLen * Math.sin(angle - Math.PI / 6));
      ctx.lineTo(arrowX - arrowLen * Math.cos(angle + Math.PI / 6), arrowY - arrowLen * Math.sin(angle + Math.PI / 6));
      ctx.closePath();
      ctx.fill();

      if (countBadge > 1) {{
        const midX = 0.25 * ax + 0.5 * cx + 0.25 * bx;
        const midY = 0.25 * ay + 0.5 * cy + 0.25 * by;
        const bFont = Math.max(9, 10 / zoom);
        ctx.font = `600 ${{bFont}}px ui-monospace, monospace`;
        ctx.fillStyle = "#0f172a";
        ctx.beginPath();
        ctx.arc(midX, midY, 8 / zoom, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = "#94a3b8";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(String(countBadge), midX, midY);
      }}
    }}

    // On-Demand Render Loop
    function render() {{
      renderRequested = false;
      const physicsMoving = stepPhysics();

      ctx.clearRect(0, 0, width, height);
      ctx.save();
      ctx.translate(cameraX, cameraY);
      ctx.scale(zoom, zoom);

      // 0. Draw Folder Enclosures (Expanded & Collapsed Super-Nodes)
      folderBoxes = {{}};
      const folderNodesMap = new Map();
      const collapsedFolderProxies = new Map();

      if (groupFolders && activeFolders.length > 0) {{
        activeNodes.forEach(n => {{
          if (!folderNodesMap.has(n.folder)) folderNodesMap.set(n.folder, []);
          folderNodesMap.get(n.folder).push(n);
        }});

        activeFolders.forEach(f => {{
          const fNodes = folderNodesMap.get(f) || [];
          if (fNodes.length === 0) return;

          const isCollapsed = collapsedFolders.has(f);
          const fIdx = folderIndexMap[f] || 0;
          const fStyle = FOLDER_STYLES[fIdx % FOLDER_STYLES.length];
          const isHovered = (hoveredFolder === f);
          const isFolderDragged = (draggedFolder === f);

          let boxX, boxY, boxW, boxH;
          if (isCollapsed) {{
            const anchor = folderAnchors[f] || {{ x: 0, y: 0 }};
            boxW = 210;
            boxH = 54;
            boxX = anchor.x - boxW / 2;
            boxY = anchor.y - boxH / 2;
            collapsedFolderProxies.set(f, {{
              x: anchor.x,
              y: anchor.y,
              radius: 28,
              folder: f,
              isFolderProxy: true
            }});
          }} else {{
            let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
            for (let i = 0; i < fNodes.length; i++) {{
              const fn = fNodes[i];
              if (fn.x < minX) minX = fn.x;
              if (fn.y < minY) minY = fn.y;
              if (fn.x > maxX) maxX = fn.x;
              if (fn.y > maxY) maxY = fn.y;
            }}
            const padX = 45 + (nodeClearance * 0.15);
            const padY = 38 + (nodeClearance * 0.15);
            boxX = minX - padX;
            boxY = minY - padY;
            boxW = (maxX - minX) + padX * 2;
            boxH = (maxY - minY) + padY * 2;
          }}

          const collapseIcon = isCollapsed ? '⊞' : '⊟';
          const badgeText = `${{collapseIcon}} 📁 ${{f}}/ (${{fNodes.length}} files)  ⠿`;
          const fFontSize = Math.max(12, 13 / zoom);
          ctx.font = `600 ${{fFontSize}}px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`;
          const textW = ctx.measureText(badgeText).width;
          const pillW = textW + (22 / zoom);
          const pillH = fFontSize * 1.8;
          const pillX = isCollapsed ? (boxX + (boxW - pillW) / 2) : (boxX + (14 / zoom));
          const pillY = isCollapsed ? (boxY + (boxH - pillH) / 2) : (boxY - (pillH / 2));

          folderBoxes[f] = {{
            boxX, boxY, boxW, boxH,
            pillX, pillY, pillW, pillH,
            fStyle, isCollapsed
          }};

          if (!isCollapsed) {{
            ctx.beginPath();
            if (ctx.roundRect) {{
              ctx.roundRect(boxX, boxY, boxW, boxH, 16);
            }} else {{
              ctx.rect(boxX, boxY, boxW, boxH);
            }}
            ctx.fillStyle = (isHovered || isFolderDragged) ? fStyle.fill.replace("0.04", "0.10") : fStyle.fill;
            ctx.fill();
            ctx.strokeStyle = (isHovered || isFolderDragged) ? fStyle.text : fStyle.stroke;
            ctx.lineWidth = (isHovered || isFolderDragged ? 2.2 : 1.4) / zoom;
            ctx.setLineDash([6 / zoom, 4 / zoom]);
            ctx.stroke();
            ctx.setLineDash([]);
          }} else {{
            ctx.beginPath();
            if (ctx.roundRect) {{
              ctx.roundRect(boxX, boxY, boxW, boxH, 12);
            }} else {{
              ctx.rect(boxX, boxY, boxW, boxH);
            }}
            ctx.fillStyle = (isHovered || isFolderDragged) ? "rgba(30, 41, 59, 0.96)" : "rgba(15, 23, 42, 0.92)";
            ctx.fill();
            ctx.strokeStyle = (isHovered || isFolderDragged) ? fStyle.text : fStyle.stroke;
            ctx.lineWidth = (isHovered || isFolderDragged ? 2.4 : 1.8) / zoom;
            ctx.stroke();
          }}

          if (!isCollapsed) {{
            ctx.beginPath();
            if (ctx.roundRect) {{
              ctx.roundRect(pillX, pillY, pillW, pillH, 6 / zoom);
            }} else {{
              ctx.rect(pillX, pillY, pillW, pillH);
            }}
            ctx.fillStyle = (isHovered || isFolderDragged) ? "rgba(30, 41, 59, 0.98)" : "rgba(15, 23, 42, 0.94)";
            ctx.fill();
            ctx.strokeStyle = (isHovered || isFolderDragged) ? fStyle.text : fStyle.stroke;
            ctx.lineWidth = (isHovered || isFolderDragged ? 1.8 : 1.0) / zoom;
            ctx.stroke();
          }}

          ctx.fillStyle = fStyle.text;
          ctx.textAlign = "left";
          ctx.textBaseline = "middle";
          ctx.fillText(badgeText, pillX + (10 / zoom), pillY + (pillH / 2));
        }});
      }}

      const activeNode = selectedNode || hoveredNode;
      const connectedSet = new Set();
      if (activeNode) {{
        connectedSet.add(activeNode.id);
        activeLinks.forEach(l => {{
          if (l.src_id === activeNode.id) connectedSet.add(l.tgt_id);
          if (l.tgt_id === activeNode.id) connectedSet.add(l.src_id);
        }});
      }}

      // Build resolved & aggregated render edges (supports collapsed folder proxies)
      const edgeMap = new Map();
      const directedPairSet = new Set();

      activeLinks.forEach(l => {{
        const srcNode = nodeById.get(l.src_id);
        const tgtNode = nodeById.get(l.tgt_id);
        if (!srcNode || !tgtNode) return;

        const srcCollapsed = groupFolders && collapsedFolders.has(srcNode.folder);
        const tgtCollapsed = groupFolders && collapsedFolders.has(tgtNode.folder);
        if (srcCollapsed && tgtCollapsed && srcNode.folder === tgtNode.folder) {{
          return; // internal edge inside collapsed folder
        }}

        const fromKey = srcCollapsed ? `folder:${{srcNode.folder}}` : srcNode.id;
        const toKey = tgtCollapsed ? `folder:${{tgtNode.folder}}` : tgtNode.id;
        const pairKey = `${{fromKey}}->${{toKey}}`;

        const fromObj = srcCollapsed ? collapsedFolderProxies.get(srcNode.folder) : srcNode;
        const toObj = tgtCollapsed ? collapsedFolderProxies.get(tgtNode.folder) : tgtNode;
        if (!fromObj || !toObj) return;

        directedPairSet.add(pairKey);

        if (!edgeMap.has(pairKey)) {{
          edgeMap.set(pairKey, {{
            fromKey, toKey,
            fromObj, toObj,
            count: 0,
            isOutbound: false,
            isInbound: false
          }});
        }}
        const entry = edgeMap.get(pairKey);
        entry.count += 1;
        if (activeNode) {{
          if (l.src_id === activeNode.id) entry.isOutbound = true;
          if (l.tgt_id === activeNode.id) entry.isInbound = true;
        }}
      }});

      const backgroundEdges = [];
      const highlightedEdges = [];

      edgeMap.forEach(edge => {{
        if (edge.isOutbound || edge.isInbound) {{
          highlightedEdges.push(edge);
        }} else {{
          backgroundEdges.push(edge);
        }}
      }});

      const focusSet = (focusHops > 0 && selectedNode) ? getFocusSet(selectedNode.id, focusHops) : null;

      function renderEdgeList(list, isHighlighted) {{
        list.forEach(e => {{
          let strokeColor = "#334155";
          let lineWidth = e.count > 1 ? Math.min(3.5, 1.3 + e.count * 0.35) : 1.2;

          if (activeNode) {{
            if (e.isOutbound) {{
              strokeColor = "#f43f5e";
              lineWidth = 2.4;
            }} else if (e.isInbound) {{
              strokeColor = "#10b981";
              lineWidth = 2.4;
            }} else {{
              strokeColor = "#1e293b";
            }}
          }}

          const reverseExists = directedPairSet.has(`${{e.toKey}}->${{e.fromKey}}`);
          const dx = e.toObj.x - e.fromObj.x;
          const dy = e.toObj.y - e.fromObj.y;
          const dist = Math.hypot(dx, dy);
          let curveOffset = 0;
          if (reverseExists) {{
            curveOffset = 26;
          }} else if (dist > 40) {{
            curveOffset = Math.min(28, Math.max(12, dist * 0.08));
          }}

          let edgeAlpha = (activeNode && !isHighlighted) ? 0.16 : (edgeDeclutter && !activeNode ? 0.42 : 0.92);
          if (focusSet && (!focusSet.has(e.fromKey) || !focusSet.has(e.toKey))) {{
            edgeAlpha = 0.04;
          }}
          if (activePathEdges) {{
            if (activePathEdges.has(`${{e.fromKey}}->${{e.toKey}}`)) {{
              strokeColor = "#facc15";
              lineWidth = 3.0;
              edgeAlpha = 1.0;
            }} else {{
              edgeAlpha = 0.08;
            }}
          }}
          ctx.globalAlpha = edgeAlpha;
          drawEdgeCurve(
            e.fromObj.x, e.fromObj.y,
            e.toObj.x, e.toObj.y,
            e.toObj.radius,
            strokeColor,
            lineWidth,
            curveOffset,
            e.count
          );
          ctx.globalAlpha = 1.0;
        }});
      }}

      renderEdgeList(backgroundEdges, false);
      renderEdgeList(highlightedEdges, true);

      // Draw Visible Nodes (skip nodes inside collapsed folders)
      activeNodes.forEach(n => {{
        if (groupFolders && collapsedFolders.has(n.folder)) return;

        const isDimmed = (focusSet && !focusSet.has(n.id)) || (activePathNodes && !activePathNodes.has(n.id)) || (activeNode && !connectedSet.has(n.id));
        const isSelected = (selectedNode && selectedNode.id === n.id);
        const isSearchMatch = searchMatchSet.has(n.id);

        ctx.globalAlpha = (focusSet && !focusSet.has(n.id)) || (activePathNodes && !activePathNodes.has(n.id)) ? 0.1 : (isDimmed ? 0.2 : 1.0);

        // Hover clearance halo
        if (hoveredNode && hoveredNode.id === n.id) {{
          ctx.beginPath();
          ctx.arc(n.x, n.y, n.radius + (nodeClearance / 2), 0, Math.PI * 2);
          ctx.strokeStyle = "rgba(56, 189, 248, 0.25)";
          ctx.lineWidth = 1.0 / zoom;
          ctx.setLineDash([4 / zoom, 4 / zoom]);
          ctx.stroke();
          ctx.setLineDash([]);
        }}

        // Search match ring
        if (isSearchMatch) {{
          ctx.beginPath();
          ctx.arc(n.x, n.y, n.radius + 7, 0, Math.PI * 2);
          ctx.strokeStyle = "#38bdf8";
          ctx.lineWidth = 2.0 / zoom;
          ctx.stroke();
        }}

        // Glow for God nodes or Selected
        if (n.is_god || isSelected) {{
          ctx.beginPath();
          ctx.arc(n.x, n.y, n.radius + (isSelected ? 5 : 3), 0, Math.PI * 2);
          ctx.fillStyle = isSelected ? "rgba(56, 189, 248, 0.45)" : "rgba(245, 158, 11, 0.35)";
          ctx.fill();
        }}

        // Node Circle
        ctx.beginPath();
        ctx.arc(n.x, n.y, n.radius, 0, Math.PI * 2);
        ctx.fillStyle = n.color;
        ctx.fill();
        ctx.strokeStyle = isSelected ? "#ffffff" : n.border_color;
        ctx.lineWidth = (isSelected ? 2.5 : 1.5) / zoom;
        ctx.stroke();

        // Label with background pill
        const labelText = n.is_god ? "★ " + n.label : n.label;
        const fontSize = Math.max(10, 11 / zoom);
        ctx.font = `${{fontSize}}px ui-monospace, monospace`;

        const textMetrics = ctx.measureText(labelText);
        const textW = textMetrics.width;
        const textH = fontSize * 1.2;
        const labelY = n.y + n.radius + (12 / zoom);

        ctx.fillStyle = isDimmed ? "rgba(15, 23, 42, 0.6)" : "rgba(15, 23, 42, 0.85)";
        ctx.fillRect(n.x - textW / 2 - 3, labelY - textH + 2, textW + 6, textH + 2);

        ctx.fillStyle = isDimmed ? "#64748b" : (n.is_god ? "#fde68a" : "#f8fafc");
        ctx.textAlign = "center";
        ctx.textBaseline = "alphabetic";
        ctx.fillText(labelText, n.x, labelY);

        ctx.globalAlpha = 1.0;
      }});

      ctx.restore();
      drawMinimap();

      if (physicsMoving) {{
        scheduleRender();
      }}
    }}

    function screenToWorld(sx, sy) {{
      return {{
        x: (sx - cameraX) / zoom,
        y: (sy - cameraY) / zoom
      }};
    }}

    function findNodeAt(sx, sy) {{
      const p = screenToWorld(sx, sy);
      for (let i = activeNodes.length - 1; i >= 0; i--) {{
        const n = activeNodes[i];
        if (groupFolders && collapsedFolders.has(n.folder)) continue;
        const dx = p.x - n.x;
        const dy = p.y - n.y;
        if (dx * dx + dy * dy <= (n.radius + 4) * (n.radius + 4)) {{
          return n;
        }}
      }}
      return null;
    }}

    function findFolderAt(wx, wy) {{
      if (!groupFolders) return null;
      for (let i = activeFolders.length - 1; i >= 0; i--) {{
        const f = activeFolders[i];
        const b = folderBoxes[f];
        if (!b) continue;
        if (wx >= b.pillX && wx <= b.pillX + b.pillW &&
            wy >= b.pillY && wy <= b.pillY + b.pillH) {{
          return {{ folder: f, isBadge: true }};
        }}
      }}
      for (let i = activeFolders.length - 1; i >= 0; i--) {{
        const f = activeFolders[i];
        const b = folderBoxes[f];
        if (!b) continue;
        if (wx >= b.boxX && wx <= b.boxX + b.boxW &&
            wy >= b.boxY && wy <= b.boxY + b.boxH) {{
          return {{ folder: f, isBadge: false }};
        }}
      }}
      return null;
    }}

    function positionTooltip(clientX, clientY) {{
      const pad = 14;
      const vw = window.innerWidth;
      const vh = window.innerHeight;
      const tw = tooltip.offsetWidth || 220;
      const th = tooltip.offsetHeight || 44;
      let left = clientX + pad;
      let top = clientY + pad;
      if (left + tw > vw - 10) left = Math.max(10, clientX - tw - pad);
      if (top + th > vh - 10) top = Math.max(10, clientY - th - pad);
      tooltip.style.left = left + "px";
      tooltip.style.top = top + "px";
    }}

    // Mouse & Dragging events
    canvas.addEventListener('contextmenu', (e) => e.preventDefault());

    container.addEventListener('dblclick', (e) => {{
      if (!groupFolders) return;
      if (e.target.closest('#sidebar') || e.target.closest('#shortcuts-modal') || e.target.closest('#canvas-controls')) return;
      const rect = canvas.getBoundingClientRect();
      const sx = e.clientX - rect.left;
      const sy = e.clientY - rect.top;
      if (findNodeAt(sx, sy)) return;
      const p = screenToWorld(sx, sy);
      const hitFolderInfo = findFolderAt(p.x, p.y);
      if (hitFolderInfo && (hitFolderInfo.isBadge || collapsedFolders.has(hitFolderInfo.folder))) {{
        const f = hitFolderInfo.folder;
        if (collapsedFolders.has(f)) {{
          collapsedFolders.delete(f);
          layoutFolderNodes(f);
        }} else {{
          collapsedFolders.add(f);
        }}
        updateCollapseButtonState();
        scheduleRender();
      }}
    }});

    container.addEventListener('mousedown', (e) => {{
      if (e.target.closest('#sidebar') || e.target.closest('#shortcuts-modal') || e.target.closest('#canvas-controls')) {{
        return;
      }}
      const rect = canvas.getBoundingClientRect();
      const sx = e.clientX - rect.left;
      const sy = e.clientY - rect.top;
      const p = screenToWorld(sx, sy);

      dragStartScreen = {{ x: e.clientX, y: e.clientY }};
      pointerMoved = false;

      if (e.button === 1 || e.button === 2) {{
        isDragging = true;
        dragStart.x = e.clientX - cameraX;
        dragStart.y = e.clientY - cameraY;
        return;
      }}

      const hitNode = findNodeAt(sx, sy);
      if (hitNode) {{
        draggedNode = hitNode;
        container.style.cursor = 'grabbing';
        return;
      }}

      if (groupFolders) {{
        const hitFolderInfo = findFolderAt(p.x, p.y);
        if (hitFolderInfo) {{
          draggedFolder = hitFolderInfo.folder;
          dragFolderStartWorld = p;
          const fNodes = activeNodes.filter(n => n.folder === draggedFolder);
          dragFolderInitialOffsets = fNodes.map(n => ({{ node: n, initX: n.x, initY: n.y }}));
          dragFolderInitialAnchor = folderAnchors[draggedFolder] ? {{ ...folderAnchors[draggedFolder] }} : {{ x: 0, y: 0 }};
          container.style.cursor = 'grabbing';
          return;
        }}
      }}

      isDragging = true;
      dragStart.x = e.clientX - cameraX;
      dragStart.y = e.clientY - cameraY;
      container.style.cursor = 'move';
    }});

    window.addEventListener('mousemove', (e) => {{
      if (draggedNode || draggedFolder || isDragging) {{
        if (Math.hypot(e.clientX - dragStartScreen.x, e.clientY - dragStartScreen.y) > 4) {{
          pointerMoved = true;
        }}
      }}

      const rect = canvas.getBoundingClientRect();
      const sx = e.clientX - rect.left;
      const sy = e.clientY - rect.top;
      const p = screenToWorld(sx, sy);

      if (draggedNode) {{
        draggedNode.x = p.x;
        draggedNode.y = p.y;
        draggedNode.vx = 0;
        draggedNode.vy = 0;
        if (groupFolders) manualFolders.add(draggedNode.folder);
        else physicsSettled = false;
        container.style.cursor = 'grabbing';
        scheduleRender();
        return;
      }}

      if (draggedFolder) {{
        const dx = p.x - dragFolderStartWorld.x;
        const dy = p.y - dragFolderStartWorld.y;
        dragFolderInitialOffsets.forEach(item => {{
          item.node.x = item.initX + dx;
          item.node.y = item.initY + dy;
          item.node.vx = 0;
          item.node.vy = 0;
        }});
        if (folderAnchors[draggedFolder]) {{
          folderAnchors[draggedFolder].x = dragFolderInitialAnchor.x + dx;
          folderAnchors[draggedFolder].y = dragFolderInitialAnchor.y + dy;
        }}
        manualFolders.add(draggedFolder);
        container.style.cursor = 'grabbing';
        scheduleRender();
        return;
      }}

      if (isDragging) {{
        cameraX = e.clientX - dragStart.x;
        cameraY = e.clientY - dragStart.y;
        container.style.cursor = 'move';
        scheduleRender();
        return;
      }}

      // Ignore hover changes when cursor is over UI overlays
      const targetEl = (e.target && e.target.closest) ? e.target : null;
      if (targetEl && (targetEl.closest('#sidebar') || targetEl.closest('#shortcuts-modal') || targetEl.closest('#canvas-controls'))) {{
        if (hoveredNode || hoveredFolder) {{
          hoveredNode = null;
          hoveredFolder = null;
          tooltip.style.display = "none";
          scheduleRender();
        }}
        return;
      }}

      const hit = findNodeAt(sx, sy);
      if (hit !== hoveredNode) {{
        hoveredNode = hit;
        if (hoveredNode) {{
          tooltip.style.display = "block";
          tooltip.innerHTML = `<b>${{escapeHtml(hoveredNode.id)}}</b><br><span style="color:#94a3b8">📁 ${{escapeHtml(hoveredNode.folder)}}/ • ${{escapeHtml(hoveredNode.lang_name)}} • Callers: ${{hoveredNode.in_degree}} | Deps: ${{hoveredNode.out_degree}} | Symbols: ${{hoveredNode.symbols_count}}</span>`;
          container.style.cursor = 'pointer';
        }} else {{
          tooltip.style.display = "none";
        }}
        scheduleRender();
      }}
      if (hoveredNode) {{
        positionTooltip(e.clientX, e.clientY);
      }}

      if (!hoveredNode && groupFolders) {{
        const hitFolderInfo = findFolderAt(p.x, p.y);
        const newHoverFolder = hitFolderInfo ? hitFolderInfo.folder : null;
        if (newHoverFolder !== hoveredFolder) {{
          hoveredFolder = newHoverFolder;
          scheduleRender();
        }}
        if (hitFolderInfo) {{
          container.style.cursor = 'grab';
          if (hitFolderInfo.isBadge || collapsedFolders.has(hitFolderInfo.folder)) {{
            tooltip.style.display = "block";
            const hint = collapsedFolders.has(hitFolderInfo.folder) ? "Double-click to expand • Drag to move" : "Drag to move • Double-click to collapse";
            tooltip.innerHTML = `<b>📁 ${{escapeHtml(hitFolderInfo.folder)}}/</b><br><span style="color:#38bdf8">${{hint}}</span>`;
            positionTooltip(e.clientX, e.clientY);
          }} else {{
            tooltip.style.display = "none";
          }}
        }} else {{
          container.style.cursor = 'default';
          tooltip.style.display = "none";
        }}
      }} else if (!hoveredNode) {{
        if (hoveredFolder !== null) {{
          hoveredFolder = null;
          scheduleRender();
        }}
        container.style.cursor = 'default';
      }}
    }});

    window.addEventListener('mouseup', () => {{
      if (draggedNode) {{
        draggedNode.vx = 0;
        draggedNode.vy = 0;
        if (!pointerMoved) {{
          selectNode(draggedNode);
        }} else if (!groupFolders) {{
          physicsSettled = false;
        }}
      }}
      if (draggedFolder) {{
        dragFolderInitialOffsets.forEach(item => {{
          item.node.vx = 0;
          item.node.vy = 0;
        }});
      }}
      draggedNode = null;
      draggedFolder = null;
      dragFolderInitialOffsets = [];
      isDragging = false;
      pointerMoved = false;
      container.style.cursor = hoveredNode ? 'pointer' : 'default';
      scheduleRender();
    }});

    sidebarEl.addEventListener('wheel', (e) => {{
      e.stopPropagation();
    }}, {{ passive: true }});

    sidebarEl.addEventListener('click', (e) => {{
      const card = e.target.closest('[data-node-id]');
      if (card) {{
        jumpToNode(card.getAttribute('data-node-id'));
      }}
    }});

    modalEl.addEventListener('wheel', (e) => {{
      e.stopPropagation();
    }}, {{ passive: true }});

    container.addEventListener('wheel', (e) => {{
      if (e.target.closest('#sidebar') || e.target.closest('#shortcuts-modal')) {{
        return;
      }}
      e.preventDefault();
      const zoomFactor = e.deltaY < 0 ? 1.15 : 0.87;
      const rect = canvas.getBoundingClientRect();
      const mx = e.clientX - rect.left;
      const my = e.clientY - rect.top;

      const nextZoom = Math.max(0.12, Math.min(zoom * zoomFactor, 4.0));
      const applied = nextZoom / zoom;
      cameraX = mx - (mx - cameraX) * applied;
      cameraY = my - (my - cameraY) * applied;
      zoom = nextZoom;
      scheduleRender();
    }}, {{ passive: false }});

    function zoomBy(factor) {{
      const cx = (sidebarEl.style.display === 'block') ? (width - 370) / 2 : width / 2;
      const cy = height / 2;
      const nextZoom = Math.max(0.12, Math.min(zoom * factor, 4.0));
      const applied = nextZoom / zoom;
      cameraX = cx - (cx - cameraX) * applied;
      cameraY = cy - (cy - cameraY) * applied;
      zoom = nextZoom;
      scheduleRender();
    }}

    function updateControlsOffset() {{
      const controls = document.getElementById('canvas-controls');
      if (!controls) return;
      controls.style.right = (sidebarEl.style.display === 'block') ? '386px' : '16px';
    }}

    function selectNode(node) {{
      selectedNode = node;
      if (groupFolders && collapsedFolders.has(node.folder)) {{
        collapsedFolders.delete(node.folder);
        layoutFolderNodes(node.folder);
        updateCollapseButtonState();
      }}
      showSidebar(node);
      scheduleRender();
    }}

    function showSidebar(node) {{
      sidebarEl.style.display = 'block';
      updateControlsOffset();
      document.getElementById('side-title').textContent = node.id;
      document.getElementById('side-summary').textContent = node.summary ? `"${{node.summary}}"` : "No top-level docstring.";

      const badgeDiv = document.getElementById('side-badge');
      badgeDiv.innerHTML = '';
      if (node.is_god) {{
        badgeDiv.innerHTML += '<span class="god-badge">★ CRITICAL GOD NODE</span> ';
      }}
      badgeDiv.innerHTML += `<span class="tag">📁 ${{escapeHtml(node.folder)}}</span> `;
      badgeDiv.innerHTML += `<span class="tag">${{escapeHtml(node.lang_name)}}</span>`;

      document.getElementById('side-metrics').innerHTML = `
        • <b>Folder:</b> ${{escapeHtml(node.folder_path)}}<br>
        • <b>In-degree (Callers):</b> ${{node.in_degree}} files<br>
        • <b>Out-degree (Dependencies):</b> ${{node.out_degree}} files<br>
        • <b>Total Symbols Defined:</b> ${{node.symbols_count}}
      `;

      const callers = allLinks.filter(l => l.tgt_id === node.id).map(l => l.src_id);
      document.getElementById('side-callers-cnt').textContent = callers.length;
      const callersDiv = document.getElementById('side-callers');
      callersDiv.innerHTML = callers.length === 0
        ? '<div style="font-size:11px;color:#64748b;">(No incoming callers - Root / Entry point)</div>'
        : callers.map(c => `<div class="item-card" data-node-id="${{escapeHtml(c)}}"><span>📄 ${{escapeHtml(c)}}</span><span style="color:#10b981;font-size:10px;">CALLER</span></div>`).join('');

      const deps = allLinks.filter(l => l.src_id === node.id).map(l => l.tgt_id);
      document.getElementById('side-deps-cnt').textContent = deps.length;
      const depsDiv = document.getElementById('side-deps');
      depsDiv.innerHTML = deps.length === 0
        ? '<div style="font-size:11px;color:#64748b;">(Zero internal dependencies)</div>'
        : deps.map(d => `<div class="item-card" data-node-id="${{escapeHtml(d)}}"><span>📦 ${{escapeHtml(d)}}</span><span style="color:#f43f5e;font-size:10px;">DEPENDENCY</span></div>`).join('');

      document.getElementById('side-syms-cnt').textContent = node.symbols.length;
      const symDiv = document.getElementById('side-symbols');
      if (node.symbols.length === 0) {{
        symDiv.innerHTML = '<div style="font-size:11px;color:#64748b;">No symbols extracted</div>';
      }} else {{
        symDiv.innerHTML = node.symbols.map(s => `
          <div class="item-card" style="cursor:default;">
            <div>
              <span style="color:#38bdf8;font-weight:600;">[${{escapeHtml(s.kind)}}]</span> <b>${{escapeHtml(s.name)}}</b>
              ${{s.doc ? `<div style="font-size:11px;color:#94a3b8;">${{escapeHtml(s.doc)}}</div>` : ''}}
            </div>
            <span style="color:#64748b;font-family:monospace;font-size:11px;">L${{s.line}}</span>
          </div>
        `).join('');
      }}
    }}

    function copySelectedPath() {{
      if (!selectedNode) return;
      const btn = document.getElementById('copy-path-btn');
      if (navigator.clipboard && navigator.clipboard.writeText) {{
        navigator.clipboard.writeText(selectedNode.id).then(() => {{
          btn.textContent = '✓';
          setTimeout(() => {{ btn.textContent = '📋'; }}, 1200);
        }}).catch(() => {{}});
      }}
    }}

    function closeSidebar() {{
      sidebarEl.style.display = 'none';
      updateControlsOffset();
      selectedNode = null;
      scheduleRender();
    }}

    function jumpToNode(id) {{
      const target = nodeById.get(id);
      if (target) {{
        selectNode(target);
        const viewW = (sidebarEl.style.display === 'block') ? Math.max(240, width - 370) : width;
        cameraX = (viewW / 2) - (target.x * zoom);
        cameraY = (height / 2) - (target.y * zoom);
        scheduleRender();
      }}
    }}

    function resetCamera() {{
      const viewW = (sidebarEl.style.display === 'block') ? Math.max(240, width - 370) : width;
      if (activeNodes.length === 0) {{
        cameraX = viewW / 2;
        cameraY = height / 2;
        zoom = 1.0;
        scheduleRender();
        return;
      }}
      let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
      activeNodes.forEach(n => {{
        const pos = (groupFolders && collapsedFolders.has(n.folder) && folderAnchors[n.folder])
          ? folderAnchors[n.folder]
          : n;
        if (pos.x < minX) minX = pos.x;
        if (pos.y < minY) minY = pos.y;
        if (pos.x > maxX) maxX = pos.x;
        if (pos.y > maxY) maxY = pos.y;
      }});
      const graphW = Math.max(220, (maxX - minX) + 220);
      const graphH = Math.max(180, (maxY - minY) + 200);
      const fitZoom = Math.min(viewW / graphW, height / graphH, 1.15);
      zoom = Math.max(0.15, fitZoom);
      const centerX = (minX + maxX) / 2;
      const centerY = (minY + maxY) / 2;
      cameraX = (viewW / 2) - (centerX * zoom);
      cameraY = (height / 2) - (centerY * zoom);
      scheduleRender();
    }}

    function togglePhysics() {{
      if (groupFolders) return;
      physicsRunning = !physicsRunning;
      if (physicsRunning) physicsSettled = false;
      updatePhysicsButtonState();
      scheduleRender();
    }}

    function refreshSearchMatches(jumpFirst = false) {{
      const searchBox = document.getElementById('search-box');
      const countEl = document.getElementById('search-count');
      const nextBtn = document.getElementById('search-next-btn');
      const q = (searchBox ? searchBox.value : '').toLowerCase().trim();

      if (!q) {{
        searchMatches = [];
        searchMatchSet.clear();
        searchMatchIdx = -1;
        if (countEl) countEl.style.display = 'none';
        if (nextBtn) nextBtn.style.display = 'none';
        return;
      }}

      searchMatches = activeNodes.filter(n =>
        n.id.toLowerCase().includes(q) || n.symbols.some(s => s.name.toLowerCase().includes(q))
      );
      searchMatchSet = new Set(searchMatches.map(n => n.id));

      if (searchMatches.length === 0) {{
        searchMatchIdx = -1;
        countEl.textContent = '0/0';
        countEl.style.color = '#f43f5e';
        countEl.style.display = 'inline';
        nextBtn.style.display = 'none';
      }} else {{
        if (jumpFirst || searchMatchIdx < 0 || searchMatchIdx >= searchMatches.length) {{
          searchMatchIdx = 0;
        }}
        countEl.textContent = `${{searchMatchIdx + 1}}/${{searchMatches.length}}`;
        countEl.style.color = '#38bdf8';
        countEl.style.display = 'inline';
        nextBtn.style.display = 'inline-block';
        if (jumpFirst) {{
          jumpToNode(searchMatches[searchMatchIdx].id);
        }}
      }}
    }}

    function stepSearchMatch(delta = 1) {{
      if (searchMatches.length === 0) return;
      searchMatchIdx = (searchMatchIdx + delta + searchMatches.length) % searchMatches.length;
      document.getElementById('search-count').textContent = `${{searchMatchIdx + 1}}/${{searchMatches.length}}`;
      jumpToNode(searchMatches[searchMatchIdx].id);
    }}

    function handleSearch() {{
      refreshSearchMatches(false);
      scheduleRender();
    }}

    function handleSearchKey(e) {{
      if (e.key === 'Enter') {{
        e.preventDefault();
        if (searchMatches.length === 0) refreshSearchMatches(true);
        else stepSearchMatch(e.shiftKey ? -1 : 1);
      }}
    }}

    function getReachableMap(startId, reverse = false) {{
      const dist = new Map();
      if (!startId) return dist;
      const adj = new Map();
      activeLinks.forEach(l => {{
        const u = reverse ? l.tgt_id : l.src_id;
        const v = reverse ? l.src_id : l.tgt_id;
        if (!adj.has(u)) adj.set(u, []);
        adj.get(u).push(v);
      }});
      const q = [startId];
      const visited = new Set([startId]);
      let d = 0;
      while (q.length > 0) {{
        const sz = q.length;
        d += 1;
        for (let i = 0; i < sz; i++) {{
          const curr = q.shift();
          const nexts = adj.get(curr) || [];
          for (let j = 0; j < nexts.length; j++) {{
            const nb = nexts[j];
            if (!visited.has(nb)) {{
              visited.add(nb);
              dist.set(nb, d);
              q.push(nb);
            }}
          }}
        }}
      }}
      return dist;
    }}

    function populatePathSelectors() {{
      const fromSel = document.getElementById('path-from');
      const toSel = document.getElementById('path-to');
      if (!fromSel || !toSel) return;
      const prevFrom = fromSel.value;
      const prevTo = toSel.value;
      const sorted = [...activeNodes].sort((a, b) => a.id.localeCompare(b.id));

      const fromReach = prevTo ? getReachableMap(prevTo, true) : null;
      const toReach = prevFrom ? getReachableMap(prevFrom, false) : null;

      const fromList = fromReach
        ? sorted.filter(n => fromReach.has(n.id)).sort((a, b) => (fromReach.get(a.id) - fromReach.get(b.id)) || a.label.localeCompare(b.label))
        : sorted;
      const toList = toReach
        ? sorted.filter(n => toReach.has(n.id)).sort((a, b) => (toReach.get(a.id) - toReach.get(b.id)) || a.label.localeCompare(b.label))
        : sorted;

      fromSel.innerHTML = '<option value="">From...</option>' + fromList.map(n => {{
        const h = fromReach ? ` (${{fromReach.get(n.id)}}h)` : '';
        return `<option value="${{escapeHtml(n.id)}}">${{escapeHtml(n.label)}}${{h}}</option>`;
      }}).join('');
      toSel.innerHTML = '<option value="">To...</option>' + toList.map(n => {{
        const h = toReach ? ` (${{toReach.get(n.id)}}h)` : '';
        return `<option value="${{escapeHtml(n.id)}}">${{escapeHtml(n.label)}}${{h}}</option>`;
      }}).join('');

      if (fromList.some(n => n.id === prevFrom) || (prevFrom && !prevTo)) fromSel.value = prevFrom;
      if (toList.some(n => n.id === prevTo) || (prevTo && !prevFrom)) toSel.value = prevTo;
    }}

    function onPathSelectChange(changedSide) {{
      const fromSel = document.getElementById('path-from');
      const toSel = document.getElementById('path-to');
      const statusEl = document.getElementById('path-status');
      const fromId = fromSel?.value || '';
      const toId = toSel?.value || '';
      populatePathSelectors();
      if (fromId && toId) {{
        runPathFinder();
      }} else if (fromId) {{
        const reach = getReachableMap(fromId, false);
        activePathNodes = new Set([fromId, ...reach.keys()]);
        activePathEdges = null;
        if (statusEl) statusEl.textContent = `${{reach.size}} reachable`;
        scheduleRender();
      }} else if (toId) {{
        const reach = getReachableMap(toId, true);
        activePathNodes = new Set([toId, ...reach.keys()]);
        activePathEdges = null;
        if (statusEl) statusEl.textContent = `${{reach.size}} callers`;
        scheduleRender();
      }} else {{
        activePathNodes = null;
        activePathEdges = null;
        if (statusEl) statusEl.textContent = '';
        scheduleRender();
      }}
    }}

    function findDependencyPath(fromId, toId) {{
      if (!fromId || !toId) return null;
      if (fromId === toId) return {{ path: [fromId], nodeSet: new Set([fromId]), edgeSet: new Set() }};
      const adj = new Map();
      activeLinks.forEach(l => {{
        if (!adj.has(l.src_id)) adj.set(l.src_id, []);
        adj.get(l.src_id).push(l.tgt_id);
      }});
      const parent = new Map();
      const visited = new Set([fromId]);
      const q = [fromId];
      let found = false;
      while (q.length > 0) {{
        const curr = q.shift();
        if (curr === toId) {{ found = true; break; }}
        const nexts = adj.get(curr) || [];
        for (let i = 0; i < nexts.length; i++) {{
          const nb = nexts[i];
          if (!visited.has(nb)) {{
            visited.add(nb);
            parent.set(nb, curr);
            q.push(nb);
          }}
        }}
      }}
      if (!found) return null;
      const path = [];
      let cur = toId;
      while (cur) {{
        path.unshift(cur);
        cur = parent.get(cur);
      }}
      const edgeSet = new Set();
      for (let i = 0; i < path.length - 1; i++) {{
        edgeSet.add(`${{path[i]}}->${{path[i + 1]}}`);
      }}
      return {{ path, nodeSet: new Set(path), edgeSet }};
    }}

    function runPathFinder() {{
      const fromId = document.getElementById('path-from')?.value || '';
      const toId = document.getElementById('path-to')?.value || '';
      const statusEl = document.getElementById('path-status');
      if (!fromId || !toId) {{
        activePathNodes = null;
        activePathEdges = null;
        if (statusEl) statusEl.textContent = '';
        scheduleRender();
        return;
      }}
      const res = findDependencyPath(fromId, toId);
      if (!res) {{
        activePathNodes = null;
        activePathEdges = null;
        if (statusEl) statusEl.textContent = 'No path';
      }} else {{
        activePathNodes = res.nodeSet;
        activePathEdges = res.edgeSet;
        if (statusEl) statusEl.textContent = `${{res.path.length - 1}} hops`;
      }}
      scheduleRender();
    }}

    let minimapBounds = null;
    function drawMinimap() {{
      const mm = document.getElementById('minimap-canvas');
      if (!mm || activeNodes.length === 0) return;
      const mctx = mm.getContext('2d');
      const mw = mm.width, mh = mm.height;
      mctx.clearRect(0, 0, mw, mh);

      let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
      activeNodes.forEach(n => {{
        if (n.x < minX) minX = n.x;
        if (n.y < minY) minY = n.y;
        if (n.x > maxX) maxX = n.x;
        if (n.y > maxY) maxY = n.y;
      }});
      const pad = 60;
      minX -= pad; minY -= pad; maxX += pad; maxY += pad;
      const spanX = Math.max(1, maxX - minX);
      const spanY = Math.max(1, maxY - minY);
      const scale = Math.min(mw / spanX, mh / spanY);
      const offX = (mw - spanX * scale) / 2;
      const offY = (mh - spanY * scale) / 2;
      minimapBounds = {{ minX, minY, scale, offX, offY }};

      activeNodes.forEach(n => {{
        const mx = offX + (n.x - minX) * scale;
        const my = offY + (n.y - minY) * scale;
        mctx.beginPath();
        mctx.arc(mx, my, n.is_god ? 3 : 2, 0, Math.PI * 2);
        mctx.fillStyle = n.is_god ? '#f59e0b' : '#38bdf8';
        mctx.fill();
      }});

      const vx = (-cameraX / zoom - minX) * scale + offX;
      const vy = (-cameraY / zoom - minY) * scale + offY;
      const vw = (width / zoom) * scale;
      const vh = (height / zoom) * scale;
      mctx.strokeStyle = '#f8fafc';
      mctx.lineWidth = 1;
      mctx.strokeRect(vx, vy, vw, vh);
    }}

    (function initMinimapEvents() {{
      const mm = document.getElementById('minimap-canvas');
      if (!mm) return;
      mm.addEventListener('mousedown', (e) => {{
        e.stopPropagation();
        if (!minimapBounds) return;
        const rect = mm.getBoundingClientRect();
        const mx = e.clientX - rect.left;
        const my = e.clientY - rect.top;
        const wx = (mx - minimapBounds.offX) / minimapBounds.scale + minimapBounds.minX;
        const wy = (my - minimapBounds.offY) / minimapBounds.scale + minimapBounds.minY;
        cameraX = width / 2 - wx * zoom;
        cameraY = height / 2 - wy * zoom;
        scheduleRender();
      }});
    }})();

    function downloadFile(filename, content, mime) {{
      const blob = new Blob([content], {{ type: mime }});
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    }}

    function exportPNG() {{
      const url = canvas.toDataURL('image/png');
      const a = document.createElement('a');
      a.href = url;
      a.download = 'reducetoken-graph.png';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
    }}

    function exportSVG() {{
      if (activeNodes.length === 0) return;
      let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
      activeNodes.forEach(n => {{
        if (n.x < minX) minX = n.x;
        if (n.y < minY) minY = n.y;
        if (n.x > maxX) maxX = n.x;
        if (n.y > maxY) maxY = n.y;
      }});
      const pad = 80;
      const vx = minX - pad, vy = minY - pad;
      const vw = Math.max(200, (maxX - minX) + pad * 2);
      const vh = Math.max(200, (maxY - minY) + pad * 2);
      let svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${{vx}} ${{vy}} ${{vw}} ${{vh}}" style="background:#090d16">`;
      activeLinks.forEach(l => {{
        const a = nodeById.get(l.src_id), b = nodeById.get(l.tgt_id);
        if (a && b) svg += `<line x1="${{a.x}}" y1="${{a.y}}" x2="${{b.x}}" y2="${{b.y}}" stroke="#334155" stroke-width="1.5"/>`;
      }});
      activeNodes.forEach(n => {{
        svg += `<circle cx="${{n.x}}" cy="${{n.y}}" r="${{n.radius}}" fill="${{n.color}}" stroke="#f8fafc" stroke-width="1.2"/>`;
        svg += `<text x="${{n.x}}" y="${{n.y + n.radius + 13}}" fill="#f8fafc" font-size="11" font-family="monospace" text-anchor="middle">${{escapeHtml(n.label)}}</text>`;
      }});
      svg += '</svg>';
      downloadFile('reducetoken-graph.svg', svg, 'image/svg+xml');
    }}

    function exportMermaid() {{
      const focusSet = (focusHops > 0 && selectedNode) ? getFocusSet(selectedNode.id, focusHops) : null;
      const nodesToExport = focusSet ? activeNodes.filter(n => focusSet.has(n.id)) : activeNodes;
      const idSet = new Set(nodesToExport.map(n => n.id));
      const sanitize = (s) => {{
        const c = s.replace(/[^a-zA-Z0-9_]/g, '_');
        return /^[0-9]/.test(c) ? 'f_' + c : c;
      }};
      const lines = ['graph LR'];
      nodesToExport.forEach(n => lines.push(`  ${{sanitize(n.id)}}["${{n.label}}"]`));
      activeLinks.forEach(l => {{
        if (idSet.has(l.src_id) && idSet.has(l.tgt_id)) {{
          lines.push(`  ${{sanitize(l.src_id)}} --> ${{sanitize(l.tgt_id)}}`);
        }}
      }});
      const mmd = lines.join('\\n');
      if (navigator.clipboard && navigator.clipboard.writeText) {{
        navigator.clipboard.writeText(mmd).catch(() => {{}});
      }}
      downloadFile('reducetoken-graph.mmd', mmd, 'text/plain');
    }}

    function handleExport(sel) {{
      const val = sel.value;
      sel.value = '';
      if (val === 'png') exportPNG();
      else if (val === 'svg') exportSVG();
      else if (val === 'mermaid') exportMermaid();
    }}

    function toggleShortcutsModal() {{
      const modal = document.getElementById('shortcuts-modal');
      modal.style.display = (modal.style.display === 'block') ? 'none' : 'block';
    }}

    window.addEventListener('keydown', (e) => {{
      const searchBox = document.getElementById('search-box');
      const isInputFocused = (document.activeElement === searchBox);

      if (e.key === 'Escape') {{
        const modal = document.getElementById('shortcuts-modal');
        if (modal.style.display === 'block') {{
          modal.style.display = 'none';
          return;
        }}
        if (isInputFocused) {{
          searchBox.blur();
          return;
        }}
        if (sidebarEl.style.display === 'block') {{
          closeSidebar();
          return;
        }}
        selectedNode = null;
        scheduleRender();
        return;
      }}

      if (isInputFocused) return;

      if (e.key === '/' || e.key === 'f' || e.key === 'F') {{
        e.preventDefault();
        searchBox.focus();
        searchBox.select();
      }} else if (e.key === ' ') {{
        e.preventDefault();
        togglePhysics();
      }} else if (e.key === 'r' || e.key === 'R') {{
        e.preventDefault();
        resetCamera();
      }} else if (e.key === '+' || e.key === '=') {{
        e.preventDefault();
        zoomBy(1.2);
      }} else if (e.key === '-' || e.key === '_') {{
        e.preventDefault();
        zoomBy(0.83);
      }} else if (e.key === 'c' || e.key === 'C') {{
        e.preventDefault();
        const chk = document.getElementById('group-folders');
        chk.checked = !chk.checked;
        toggleFolderGrouping();
      }} else if (e.key === 'i' || e.key === 'I') {{
        e.preventDefault();
        const chk = document.getElementById('hide-isolated');
        chk.checked = !chk.checked;
        updateFilters();
      }} else if (e.key === 'g' || e.key === 'G') {{
        e.preventDefault();
        const catSel = document.getElementById('category-filter');
        catSel.value = (catSel.value === 'god') ? 'all' : 'god';
        updateFilters();
      }} else if (e.key === 'b' || e.key === 'B') {{
        e.preventDefault();
        toggleControlPanel();
      }} else if (e.key === '?') {{
        e.preventDefault();
        toggleShortcutsModal();
      }}
    }});

    const ctrlPanelEl = document.getElementById('control-panel');
    if (ctrlPanelEl) {{
      ctrlPanelEl.addEventListener('wheel', (e) => e.stopPropagation(), {{ passive: true }});
      toggleControlPanel(window.innerWidth >= 1100);
    }}
    updateFocusMode(0);
    initLanguageOptions();
    updateFilters();
    resetCamera();
  </script>
</body>
</html>
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html_content, encoding="utf-8")
    return output_path


def find_chrome_binary() -> Optional[str]:
    """Find Google Chrome executable across platforms."""
    if sys.platform == "win32":
        candidates = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
            os.path.expandvars(r"%PROGRAMFILES%\Google\Chrome\Application\chrome.exe"),
            os.path.expandvars(r"%PROGRAMFILES(X86)%\Google\Chrome\Application\chrome.exe"),
        ]
        for c in candidates:
            if os.path.isfile(c):
                return c
    elif sys.platform == "darwin":
        cand = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
        if os.path.isfile(cand):
            return cand
    elif sys.platform.startswith("linux"):
        for cand in ("google-chrome", "google-chrome-stable", "chromium-browser", "chromium"):
            if shutil.which(cand):
                return cand
    return None


def launch_browser(target_path: Path):
    """Directly launch Google Chrome (or system default browser) and bring it to foreground."""
    resolved = str(target_path.resolve())

    # 1. Windows: Try direct Chrome binary first (no cmd flash), then shell start, then os.startfile
    if sys.platform == "win32":
        chrome = find_chrome_binary()
        if chrome:
            try:
                subprocess.Popen([chrome, resolved], shell=False)
                return
            except Exception:
                pass

        try:
            res = subprocess.run(f'cmd /c start "" chrome "{resolved}"', shell=True, check=False)
            if res.returncode == 0:
                return
        except Exception:
            pass

        try:
            os.startfile(resolved)
            return
        except Exception:
            pass

    # 3. macOS
    elif sys.platform == "darwin":
        try:
            res = subprocess.run(["open", resolved], check=False)
            if res.returncode == 0:
                return
        except Exception:
            pass

    # 4. Linux
    elif sys.platform.startswith("linux"):
        try:
            res = subprocess.run(["xdg-open", resolved], check=False)
            if res.returncode == 0:
                return
        except Exception:
            pass

    # 5. Standard fallback
    webbrowser.open(target_path.resolve().as_uri())


def open_web_graph(root_dir: Path) -> Path:
    """Regenerate latest Web Graph HTML and immediately open it in default browser."""
    from reducetoken.cli import run_pipeline
    graph = run_pipeline(root_dir, force=False, verbose=False)
    html_file = root_dir / ".codegraph" / "graph.html"
    generate_web_graph_html(graph, html_file)
    launch_browser(html_file)
    return html_file
