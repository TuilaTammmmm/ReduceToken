# Agent DSL Specification & Subgraph Output

## 1. Default 1-Hop Subgraph (`format="default"`)

```text
=== REDUCETOKEN SUBGRAPH (Compact Context) ===
TARGET FILE: src/auth/jwt.py
DEFINES: class AuthManager() [L12], function verify_token() [L42]
IMPORTS (1): src/config.py
IMPORTED BY (2): src/api/middleware.py, src/routes/user.py
RECOMMENDED ACTION: Read only 'src/auth/jwt.py'. Do NOT read entire directory.
==============================================
```

## 2. Multi-Hop AI Graph (`format="ai", depth=2`)

Zero ANSI, zero emoji, and no edge truncation. Uses short node IDs (`n0..nK`):

```text
ROOT: src/auth/jwt.py [ROOT|GOD]
NODES: n0:src/auth/jwt.py[ROOT|GOD] (AuthManager:L12,verify_token:L42) | n1:src/config.py (load_cfg:L5) | n2:src/api/middleware.py[ENTRY] (auth_guard:L18)
EDGES: n0->n1, n2->n0
```

## 3. Mermaid Output (`format="mermaid"`)

Generates a `graph LR` block with sanitized node IDs ready to render in chat for the user.
