---
status: accepted
summary: A message sent during a turn waits in a mailbox, and the loop stops after the current step so it can go in.
governs:
  - mail.blood
  - mail_tests.blood
  - agent.blood
  - claude.blood
  - tui.blood
  - chat.blood
  - rpc.blood
  - rpc_serve.blood
  - main.blood
---

# A queued message ends the step, not the turn

A person or a coordinator corrects a running agent by typing. The message waits in a `Mailbox` until the reply in progress and all its tool calls are done. Then `run_turn` returns `Steered`, and its caller prepares the message as it would any prompt and calls it again. So skills, templates and images work the same, the loop needs no workspace, and a new message brings a new `max_turns`.

## Rules

- `Steered` is not an ending. The caller goes on with the next message, or with an empty prompt if the message came to nothing, as an unknown command does. An empty prompt adds no message.
- Every tool call of the step is answered first, because an API refuses a history with an open call.
- One message goes in per step, oldest first, as pi does by default.
- Blood Lite's own commands wait for the end of the turn. On screen, what was sent after one waits with it, so the order holds. Over RPC a `steer` passes a `follow_up`, as in pi.
- After Esc or a failure the queue goes back to the input box. Sending it would undo the Esc, or meet the same failure. An RPC client has no box, so `rpc_run` keeps the queue and says so by `true`: it goes in with the next prompt, or `clear_queue` returns it. pi does the same after `abort`; after a failure it sends the queue at once, which we do not.
- The program status stays "working" until the queue is empty. Otherwise Orca would report the turn as done while a message still waits.
- `answer_to`: only a whole line answers a question, on screen, in `--plain` and over RPC. A person types ahead, so a single key would let the "a" in "add tests" grant "always". Any other line is queued and the question stays.
- "Always" answers only a question that offers it. A trust question does not, and takes nothing but a yes.
- `Mailbox.Plain` reads the terminal between steps and while a tool runs, never during a question, when `ask_by_line` reads it and hands on what is no answer, and never when stdin is not a terminal.

## Claude Code

Claude Code runs its own loop, so the message is handed to it at once and it puts it in after the tool call in progress. It says when it did, and until then `cancel_async_message` takes it back. Its input stays open until it has answered every message it was given, and closing the input is what ends it. Text that starts with `/`, and messages with images, wait for the end of the turn: Claude Code would read the first as one of its own commands.
