---
status: accepted
summary: Every message is appended to the session file as it happens; going back, cutting and compacting add records and remove nothing.
governs:
  - session.blood
  - message.blood
  - images.blood
---

# A session file is only appended to

Each message is written as it happens, so a killed process loses at most the one in flight. Going back, cutting an output and compacting are records too, and the history before them can still be opened.

## Rules

- `Session.nodes` holds every message there has been. `messages` is the path from a root to the current leaf.
- `apply_compaction` starts a new root at the summary, with copies of the kept messages under it.
- `Session.load`: a torn last line is what a kill leaves, so it is dropped and the next append starts on a fresh line. Damage anywhere earlier is an error.
- `Session.repair` answers calls a killed run left open, because the API refuses a history with unanswered calls.
- A line is the message's OpenAI wire form, so there is one encoder and one decoder.
- `ToolCall.arguments` stays the text the model wrote, which may not be valid JSON.
- `session_id` makes names that sort by time and are safe as file names.
- `claude_seen` counts the messages Claude Code's own session has seen. That session keeps its own history, so compacting marks everything as seen, and going back drops it because it followed the old path.
- `Message.images` holds `data:` URLs, not paths, so a resumed session still has them.
