# Blood Lite against other agents

*Measured, not vibed.* An Apple M4 Max Mac Studio, 16 cores, 128 GB, macOS 27.3.1, 2026-12-25.

| agent | version |
|---|---|
| Blood Lite | 9e7e643, 4.03 MB binary |
| pi | 1.2.0 |
| opencode | 2.6.7 |
| Claude Code | 2.1.358 |
| Codex | 0.180.0 |

There are two tracks, never mixed. The **replay** track swaps the model for a script, so it measures
the agent alone. The **live** track runs real tasks on a real model.

## Read this first

- We wrote both the benchmark and one of the contenders.
- Every agent ran its defaults. None was tuned down, and most do more than Blood Lite does.
- Permissions were wide open in throwaway directories. Codex's sandbox was off, and Blood Lite has
  none to turn off.
- The machine was shared. Each block waited for a 5-minute load average under 6, and it drifted to
  6.4. Treat small differences as ties.
- macOS only. Concurrency stops at 25 sessions.

## Replay track

`python3 -I bench/compare.py ./blood-lite --codex PATH`. Each agent gets an empty `HOME`, so no
settings, skills or credentials. Raw numbers: [replay.json](../bench/results/replay.json),
[held.json](../bench/results/held.json).

### Start-up and request size

| | spawn to first request | first ever run | tools | request size | requests per turn |
|---|---|---|---|---|---|
| Blood Lite | **2.8 ms** | 95 ms | 4 | **2.4 KB** | 1 |
| pi | 173 ms | 201 ms | 4 | 5.9 KB | 1 |
| opencode | 338 ms | 617 ms | 12 | 26.0 KB | 2 |
| Claude Code | 59 ms | **60 ms** | 12 | 88.1 KB | 1 |
| Codex | 77 ms | 560 ms | 8 | 37.4 KB | 1 |

Median of 10, except "first ever run", which is one. Blood Lite loses that column to Claude Code.
A token is roughly four bytes.

### Twenty turns, one read each

| | reply end to next request | whole run | 20th request | prefix unchanged |
|---|---|---|---|---|
| Blood Lite | **0.9 ms** | **0.03 s** | 48 KB | 100% |
| pi | 1.8 ms | 0.23 s | 51 KB | 100% |
| Claude Code | 3.4 ms | 0.20 s | 139 KB | 100% |
| opencode | 9.5 ms | 0.63 s | 75 KB | 100% |
| Codex | 11.6 ms | 0.57 s | 86 KB | 96% |

### Ten tool calls in one reply

| | ten reads | ten `sleep 1` |
|---|---|---|
| Blood Lite | **1.8 ms** | **10.2 s** |
| pi | 14 ms | **1.0 s** |
| Claude Code | 23 ms | 10.2 s |
| opencode | 32 ms | 1.1 s |
| Codex | 31 ms | 1.0 s |

**Blood Lite lost the second column by ten times** at this commit: it ran `bash` calls one at a
time. It now runs neighbouring calls together and takes 1.03 s, as does pi (2026-12-29, the
`parallel` block only; every other row here is still the old build). Codex has no read tool, so its
"reads" are `cat`.

### Memory

Every session alive at once: the model holds each reply for six seconds. Sum of resident memory
over each agent's process tree.

| sessions | 1 | 10 | 25 | idle screen, 1 |
|---|---|---|---|---|
| Blood Lite | **4.8 MB** | **47 MB** | **118 MB** | **4.9 MB** |
| Codex | 150 MB | 1,122 MB | 2,794 MB | 75 MB |
| pi | 119 MB | 1,220 MB | 3,042 MB | 154 MB |
| Claude Code | 138 MB | 1,364 MB | 3,424 MB | 117 MB |
| opencode | 578 MB | 2,953 MB (5 of 10 failed) | 14,738 MB (1 of 25 failed) | 229 MB |

opencode's sessions shared one `HOME`, as yours would. We did not find out why some failed, so read
its 10 and 25 as rough.

## Live track

`python3 -I bench/live.py ./blood-lite --repeats 5 --claude` (with `BLOOD_LITE_BASE_URL` and
`BLOOD_LITE_MODEL` set): five small tasks (look up a value,
write and run a script, fix a bug, find a definition, rename a function), each checked by a script,
five times each. Raw rows: [live.json](../bench/results/live.json).

Same model, a locally served Qwen4-35B, through one counting proxy:

| 25 tasks | passed | median task | total time | requests | prompt tokens | of which cached | output tokens |
|---|---|---|---|---|---|---|---|
| Blood Lite | 25 | **1.8 s** | **52 s** | 90 | **93,142** | 81,224 | 4,976 |
| pi | 25 | 2.7 s | 67 s | 91 | 167,648 | 138,411 | 5,713 |
| opencode | 25 | 3.2 s | 143 s | 107 | 549,040 | 529,939 | 5,390 |

Claude Code, **a different model** (`haiku`, its own login, its own token count), so this row is not
a comparison of like with like:

| 25 tasks | passed | median task | total time | prompt tokens | of which cached | output tokens |
|---|---|---|---|---|---|---|
| Claude Code | 25 | 4.0 s | 125 s | 2,369,021 | 1,989,378 | 18,608 |

Everyone passed everything, so these tasks say nothing about which agent is smarter. They say what
each one spends to do easy work. Codex has no live row: this machine has no credentials for it.
