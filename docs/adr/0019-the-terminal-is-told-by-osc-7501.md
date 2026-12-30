---
status: accepted
summary: Working, blocked and done go to the terminal as OSC 7501 program status, which others ignore.
governs:
  - status.blood
  - status_tests.blood
  - main.blood
---

# The terminal is told by OSC 7501

Orca reads `OSC 7501` program status from any terminal, and terminals that do not know the sequence ignore it. So Blood Lite needs no hook or plugin to say that it works, waits or is done.

## Rules

- `Status.Clear` means no turn has run. `Idle` would show as finished. A question asked while starting up leaves "working" behind it, so `repl` clears the status before the first prompt.
- `plain_text`: the reader drops a whole report that holds a control character, C1 ones included, or that is over 2048 bytes. Control characters become spaces, and `STATUS_BYTES` cuts the message at 1500 on a character boundary.
- `report_status` writes to stderr, only when that is a terminal. The screen writes its own through `Screen.status`. A status that cannot be written is not worth failing a turn over.
