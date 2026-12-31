---
status: accepted
summary: A turn on the claude-cli provider is one run of `claude -p`, with its own session, tools and permission rules.
governs:
  - claude.blood
  - agent.blood
  - providers.blood
  - main.blood
---

# Claude Code runs its own turn

A turn is one run of `claude -p`. It holds its own session and runs its own tools under its own rules, and Blood Lite shows what it says it did.

## Rules

- `claude_args` loads only the user's own settings. A repository's settings can run hooks, and nothing here has asked whether to trust it.
- `claude_mode`: under `-p`, Claude Code denies whatever would need an answer.
- `SECRET_GLOBS` says what `is_secret` says, in Claude Code's rule syntax. Its matching ignores case, and a rule that matches a folder covers what is in it. The rules bind its file tools only, not its `bash`.
- `claude_turn` sends the prompt on stdin as a JSON message, so it is never read as a flag and more can follow it (0021). It ends the process on every way out, a failed write to the session included.
- `run_turn` leaves out our own system prompt: Claude Code has instructions for its own tools and gets only what we add to ours.
- `claude_prompt` tells it only what it has not seen, which is what another model did since its last turn.
- `stop_tree`: Claude Code starts commands in process groups of their own, which killing it would leave running. It is asked to stop first, with its pipe kept drained so it can finish writing. Then whatever it started and did not end is killed.
- `attach` loads no image for it. Claude Code reads files itself and only needs the name.
