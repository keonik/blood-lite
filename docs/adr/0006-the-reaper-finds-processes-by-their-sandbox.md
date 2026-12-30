---
status: accepted
summary: After each sandboxed command a second process kills everything still under that command's profile.
governs:
  - box.c
  - sandbox.blood
  - tools.blood
  - sandbox_tests.blood
---

# The reaper finds processes by their sandbox

A process that calls `setsid` leaves its process group but not its sandbox. Each command's profile allows looking up one made-up Mach service name and denies its twin (`marks`), so only that command's processes answer yes to one and no to the other.

## Rules

- The marks are service names, not paths: `sandbox_check` denies any path that does not exist, so path marks match nothing.
- The reaper is this program run with `--reap`, holding a pipe, so it also acts when Blood Lite is killed.
- `start_bash`: if the reaper cannot start, the command is stopped.
- `bl_reap` repeats until a pass finds nothing, because a process may fork while being looked for.
- Unit tests run without the reaper, since a test binary has no `--reap`. `bench/escape.py` attacks it on the built program.
