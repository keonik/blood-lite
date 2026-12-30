---
status: accepted
summary: An extension or MCP server is started for a call and left after it, so nothing runs while idle and no state carries over.
governs:
  - extensions.blood
  - mcp.blood
---

# Extensions and MCP servers live for one call

Blood cannot load a plugin into a running program. Each call to an extension starts its program, writes one JSON line and reads one JSON object back. MCP servers are started, or contacted, the same way. A crash is only a failed call, startup reads nothing but the manifests, and nothing runs while idle.

## Rules

- `mcp_spec` offers one tool that lists, describes and calls, so a server's schemas cost nothing until asked for.
- `before_tool`: a hook that fails refuses the call, so a broken guard does not let everything through.
- `load_extensions` goes in folder order, so the tool list, and with it the prompt cache, stays the same between runs.
- `wait_for` reads only stdout. `read_stdout_within` empties stderr while it waits, so a server that logs a lot does not stall.
- `post` gives curl the URL, headers and body on stdin, so no token shows in `ps`. It skips interim responses such as 100 Continue, which come before the real one.
