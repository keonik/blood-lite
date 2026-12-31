---
status: accepted
summary: The resident server waits in the kernel, checks before it calls the model, and takes orders only from its own user.
governs:
  - serve.blood
---

# An idle server spends nothing

`serve` answers one request per connection and does one run at a time. A schedule runs a shell check first and calls the model only if that exits 0, so an idle server waits in the kernel and spends nothing.

## Rules

- `load_schedules` reads only the user's own file. A repository must not be able to schedule anything.
- `serve` opens its socket with mode 0600, so only this user may connect.
- A socket nobody answers on is what a killed server left behind, so it is replaced.
- `resident_args` copies every option `serve` was started with and changes only the prompt and the session, so a new option cannot be forgotten here.
- `resident_run` cannot ask, so what would prompt is refused.
