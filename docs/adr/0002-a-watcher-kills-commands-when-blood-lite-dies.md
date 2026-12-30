---
status: accepted
summary: A bash holding a pipe from Blood Lite kills running process groups if the pipe closes without a word.
governs:
  - tools.blood
  - bench/attack.py
---

# A watcher kills commands when Blood Lite dies

Nothing tells a process group that its parent was killed, so commands would outlive a SIGKILL. `watch_over` starts a `bash` in its own group holding a pipe from Blood Lite. If the pipe closes with nothing written, Blood Lite is gone and the watcher kills the groups.

## Rules

- A command gets a watcher only after `UNWATCHED_NS`, because most end sooner and a process each would cost more than they do. Once a watcher exists, later commands join it at once. `bench/attack.py` waits past that time before it strikes.
- The new watcher is up before the old one stands down, so no command is uncovered between them.
- If the watcher cannot start, commands still run. Every orderly way out still kills them.
