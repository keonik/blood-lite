---
status: accepted
summary: Script options carry pi's names, and an option that cannot be honoured stops the run instead of being guessed at.
governs:
  - options.blood
  - options_tests.blood
  - main.blood
  - session.blood
  - permissions.blood
  - claude.blood
  - serve.blood
---

# A script gets exactly what it asked for

Nobody watches a script's stderr. A run that picked the wrong session, or kept a tool the script meant to remove, looks like a run that worked. So options that contradict each other, a missing `@file` and an image the model cannot see end the run with a reason.

## Rules

- Names are pi's where the meaning is pi's. `--resume` needs an id here and opens a picker there, so it has no `-r`.
- `ToolPick` is applied twice: a tool that is off is left out of the request, and `gate`, `perform` and the agent branch refuse a call to it, because models call tools they were never offered.
- `--tools` is stricter than in pi, where MCP tools survive it. `-t read` means only `read`.
- A tool name that matches nothing is only a note. pi's `grep`, `find` and `ls` do not exist here, and a script that lists them still works.
- `Session.opening` holds the folder until the first message is written, so a session file starts with its folder and an empty session still leaves no file. `last_session` reads only the first `SESSION_HEAD` bytes of each, newest first.
- Child agents' sessions and those of `serve` have no folder, so `--continue` cannot pick them up.
- An empty session path means nothing is saved. `append_line` and `child_session` check it; Claude Code gets `--no-session-persistence`, and the transcript with each prompt.
- Commands and image paths are looked for in the prompt the user typed, never in stdin or a file. A piped diff that mentions `/tmp/x.png` attaches nothing.
- `resident_run` takes all of `serve`'s options. It used to copy some, and `--sandbox on` was not among them.
