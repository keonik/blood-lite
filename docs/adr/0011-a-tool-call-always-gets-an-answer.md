---
status: accepted
summary: Whatever goes wrong with a tool call becomes text for the model, and one thread watches every running command.
governs:
  - tools.blood
  - batch.blood
  - agent.blood
  - batch_tests.blood
  - extensions.blood
---

# A tool call always gets an answer

An API refuses a history with an unanswered call, and a model can often fix a mistake it is told about. So a tool never fails the turn: its problem becomes the text the model reads, after Ctrl+C too.

## Rules

- `run_tool` and `run_read` use the path the permission gate judged, not the one in the arguments.
- A picture that cannot be shown is an answer too: `answer_message` puts the reason in the result.
- `bash_wave` watches all commands from one thread, because a subprocess cannot be handed to another task. A command alone may wait on its pipe. With others running, no wait may hold up the rest.
- A closed pipe answers at once, so the loop sleeps when nothing came. Otherwise it would spin while processes finish.
- `drain` treats a timeout as the quiet case, not as a fault.
- `perform_bash`: the gate allows `cat x` for what `x` is when it looks. A command that may write never runs beside one judged that way, whichever came first.
- `bash_run`: a hook that watches calls sees them one by one, so nothing runs together past it.
- `perform_reads` gates each read in turn, so prompts come one at a time.
- The swap test in `batch_tests.blood` holds `cat` on a pipe before it opens the second file, long enough for a neighbour to swap that file.
