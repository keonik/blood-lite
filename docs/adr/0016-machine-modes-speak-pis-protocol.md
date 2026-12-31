---
status: accepted
summary: JSON and RPC modes write pi's events and nothing else on stdout, so a client made for pi can read them.
governs:
  - events.blood
  - rpc.blood
  - rpc_serve.blood
  - main.blood
  - modes_tests.blood
---

# Machine modes speak pi's protocol

`--mode json` writes pi's event stream and `--mode rpc` takes pi's commands, one JSON object per line, so a client made for pi works. What the agent says about itself still goes to stderr.

## Rules

- In JSON mode the model layer goes inside the event layer, so what it prints becomes events.
- JSON mode cannot ask. `build_policy` sets `can_prompt` to false, so its terminal approver is never reached.
- `json_object` sends `{}` for arguments that are not a JSON object, because models do write broken ones.
- `emit` ignores a failed write: a reader that has gone away wants nothing more.
- `Commands.poll` answers `abort`, `steer`, `follow_up`, `clear_queue` and a `prompt` with a `streamingBehavior` at once. Every other command waits: a prompt runs to its end first, and what arrives during a question goes back to the front of the queue.
