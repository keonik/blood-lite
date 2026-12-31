---
status: accepted
summary: A request that failed for a passing reason is sent again up to three times by the agent loop, and nothing of the failed reply is kept.
governs:
  - retry.blood
  - retry_tests.blood
  - model.blood
  - stream.blood
  - agent.blood
  - context.blood
  - events.blood
---

# A failed reply is asked for again as a whole

A server error, a rate limit or a stream cut partway used to end the run, which killed unattended workers partway through a task. `complete_patiently` now asks again. It sits in the agent loop and not in the HTTP layer, so the screen, `--plain`, JSON and RPC all report it, and Esc ends the wait like any other work.

## Rules

- Three more tries, after 2, 5 and 15 seconds: long enough for a gateway restart or a key rotation.
- `Retry-After` can make a wait longer, never shorter. Over 60 seconds Blood Lite stops and says how long the server asked for, because a person or a coordinator can plan for that better than a silent wait.
- `passing_status` retries 408, 429 and server errors. It never retries a refused request (400, 401, 403, 404, 413, 422), nor a 429 that says the quota is spent. Waiting changes none of those.
- `quota_spent` goes by the error's `code` and `type` where it has one, and only otherwise by its words. An ordinary rate-limit message may point to a billing page.
- An error inside a stream is judged by its code, and only without one by its words.
- A certificate or address fault is not retried. A refused connection is.
- Tools run only from a reply that ended without an error, so a retry can never repeat a call. A cut reply enters neither the session nor the next request. On screen its text turns dim and is said to be dropped.
- `sit_out` goes by the clock, because short sleeps stretch at background priority. It counts its sleeps too, so a stopped clock cannot hold it.
- The failed tries do not count against `max_turns`.
- Child agents retry in the worker, inside their time limit, and take `Retry-After` only as seconds, because the worker has no clock.
- Claude Code retries by itself, so its turns are left alone.
