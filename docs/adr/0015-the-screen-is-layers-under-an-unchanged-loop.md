---
status: accepted
summary: The full screen answers the services the agent loop already uses, and its state holds no terminal handles.
governs:
  - tui.blood
  - chat.blood
  - main.blood
  - events.blood
---

# The screen is layers under an unchanged loop

The agent loop prints, asks, polls and reports through `Stdio`, `Approver`, `Interrupt`, `Observer` and `Model`. The screen provides those services, so the loop is the same in every mode. `chat.blood` holds what is shown and takes keys without a terminal, so tests drive it with `tui.TestApp`. `tui.blood` owns the terminal.

## Rules

- `Screen.note` takes in what was printed before it writes, so the log keeps its order.
- `Interrupt.Screen` draws and reads keys whenever it is asked. That keeps the screen alive while a tool runs.
- `visible_lines` wraps from the newest entry back, only as far as the view reaches, so a long transcript costs no more to draw.
- `Screen.pick` starts lists of history at the bottom, because they read newest last.
- `step` disarms Ctrl+C after two seconds, so two presses quit only when they come close together.
- `Ui.status` keeps the status last sent, to send it again after a question.
- `session_on_screen` describes the status line before `set_up`, which may ask a question.
- `ToScreen` treats an empty line as the end of a reply, not as a note.
- `write_err_bytes` carries only the model's reasoning, here and in `Stdio.Json`.
