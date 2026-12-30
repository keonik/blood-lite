---
status: accepted
summary: Model requests run in a worker task and reach the screen through channels, and Ctrl+C is polled beside each request.
governs:
  - model.blood
  - interrupt.blood
  - stream.blood
  - providers.blood
  - parity_tests.blood
  - main.blood
---

# The screen and the HTTP client meet through channels

A layer that needs both `Screen` and `http.Client` fails the build's thread-safety check. So `Model.Worker` sends requests to a worker task and keeps watch on this thread.

## Rules

- `watch_interrupt` polls: a wait for a signal cannot be cancelled, so a finished request waits out the slice in progress. Slices are short while a reply may be quick, and longer after.
- `Interrupt.Signal` holds SIGINT for as long as it is provided, so Ctrl+C ends the turn and not the process. Once seen it stays seen.
- `client_config` allows plain HTTP, because model servers often run on this machine and the client refuses it by default. Idle connections are dropped after two seconds: a gateway may close one after a few, and reusing it costs a failed request and a retry.
- `Reply.retryable` means nothing arrived and the fault looks passing. The waits of 2, 5 and 15 seconds outlast a gateway restart or a key rotation.
- `receive` stops when stdout is gone, because nobody is reading.
- `Catalog.resolve`: ids may hold a slash, so a listed id wins over reading the name as provider and id.
- `run_screen` keeps the screen on its thread. Leaving the inner block drops the senders, which is what ends the worker.
- `turn` watches Ctrl+C only while a turn runs. At the prompt it quits as usual.
