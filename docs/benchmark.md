# Blood Lite against other agents

*Measured, not vibed.* An Apple M4 Max Mac Studio, 16 cores, 128 GB, macOS 27.3.1, 2026-12-25.

| agent | version |
|---|---|
| Blood Lite | 9e7e643, 4.03 MB binary |
| pi | 1.2.0 |
| opencode | 2.6.7 |
| Claude Code | 2.1.358 |
| Codex | 0.180.0 |

There are three tracks, never mixed. The **replay** track swaps the model for a script, so it
measures the agent alone. The **live** track runs real tasks on a real model. The
[same-model track](#same-model-track-blood-lite-and-claude-code) puts Blood Lite and Claude Code on
one local model.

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

## Same-model track: Blood Lite and Claude Code

**A local open model, not a Claude model. Nothing here says anything about Claude models, or about
how either agent behaves on a hosted API.** Run on 1 January 2027 on an Apple M4 Max Mac (16 cores,
128 GB, macOS 27.3.1). Raw rows: [local.json](../bench/results/local.json).

With the prompt cache kept, Blood Lite took 247 s over 30 runs and Claude Code 510 s, 2.1 times as
long. With the cache cleared before every run it was 261 s against 797 s, 3.1 times. Both passed
30 of 30 in both.

**This replaces an earlier run** (28 and 29 December 2026: 241 s against 907 s). Do not compare the
two sets of totals. Blood Lite has changed since, five of the ten tasks have been written again
because the earlier ones were never published, the harness is new, and the earlier run only cleared
the cache.

| | |
|---|---|
| Blood Lite | b8b969f, built with Blood 0.0.27 |
| Claude Code | 2.1.358 |
| model | `qwen4-35b-a3b`: unsloth/Qwen4-35B-A3B-GGUF at 3260a77, UD-Q4_K_M |
| server | llama-server, llama.cpp build 13368 (7b923e60a), one slot, 131,072 context |
| effort | `low`, forced on both |
| sampling | temperature 1.0, top_p 0.95, top_k 20, min_p 0, no penalties, 8,192 reply tokens, forced on both |
| tools offered | Blood Lite 5, Claude Code 12; neither started a child agent |

The server was started as

```sh
llama-server -m MODEL.gguf --alias qwen4-35b-a3b -c 131072 -np 1 --jinja \
  --temp 1.0 --top-p 0.95 --top-k 20 --min-p 0 --slot-save-path DIR
```

with `--cache-ram 0` added when the cache was to be cleared.

Blood Lite used the server's `/v1/chat/completions` and Claude Code its `/v1/messages`, each through
a counting proxy that also forced effort and sampling. Each ran one prompt with `-p`:

- Blood Lite with `--permissions yolo`, an empty `HOME`, and `BLOOD_LITE_BASE_URL` and
  `BLOOD_LITE_MODEL` set.
- Claude Code with `--model qwen4-35b-a3b --dangerously-skip-permissions`, an empty
  `CLAUDE_CONFIG_DIR`, `ANTHROPIC_BASE_URL` at the proxy, a dummy `ANTHROPIC_API_KEY` and no login,
  the three `ANTHROPIC_DEFAULT_*_MODEL` variables set to the same model,
  `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`, `DISABLE_AUTOUPDATER=1` and
  `CLAUDE_CODE_ATTRIBUTION_HEADER=0`, which keeps that header from spoiling a local prompt cache.
  It warned that it did not know the model and assumed a 1M-token window; no task came near the
  server's limit.

### What the cache held

**Kept.** Each agent had its own llama-server, both up for the whole series and never erased, with
llama-server's default prompt cache in RAM (8 GiB). One `lookup` run each came first and is not
counted. Every run used the same project and `HOME` paths, emptied each time, so the system prompt
stayed the same. At the median a run's first request found about 759 of 782 tokens cached for Blood Lite
and 9,550 of 11,906 for Claude Code. The second and third repeats send the same prompt as the first,
so they reuse more than new work would.

**Cleared.** One server with `--cache-ram 0`, and its slot erased before every run: the first request
of every run found nothing cached. Caching within a run stayed on.

### Tasks

Ten one-shot tasks, three times each, the agents taking turns to go first, each checked by a script:
look up a value, write and run a script, fix a one-line bug, find a definition, rename a function,
run three 8-second scripts, fix one bug in a file of 400 functions, fix two bugs across modules,
implement a short spec, and edit 30 files. The prompts and checks are in
[same_model_tasks.py](../bench/same_model_tasks.py).

### Cache kept

| 30 runs each | Blood Lite | Claude Code |
|---|---|---|
| passed | 30/30 | 30/30 |
| **wall time, s** | **247.3** | **510.2** |
| wall time of each repeat, s | 69 / 99 / 79 | 186 / 158 / 166 |
| of that, waiting on the model, s | 173.1 | 448.7 |
| model requests | 118 | 131 |
| prompt tokens | 195,307 | 1,768,214 |
| of which cached | 163,305 | 1,660,560 |
| of which not cached | 32,002 | 107,654 |
| output tokens | 10,011 | 24,719 |
| tool calls | 96 | 117 |

Wall time, median (range):

| task | Blood Lite, s | Claude Code, s |
|---|---|---|
| lookup | 0.8 (0.7–0.9) | 4.7 (2.5–5.4) |
| write | 3.1 (3.0–3.6) | 6.8 (6.0–7.1) |
| fix | 3.2 (3.2–3.4) | 7.5 (6.7–9.4) |
| search | 0.8 (0.8–1.3) | 4.6 (4.5–4.8) |
| rename | 2.1 (2.0–3.1) | 9.5 (8.6–10.2) |
| slow | 26.2 (25.8–26.6) | 26.1 (12.6–26.5) |
| bigfile | 9.9 (8.3–9.9) | 23.2 (20.1–24.1) |
| twobugs | 6.1 (5.6–9.0) | 15.7 (14.8–15.9) |
| spec | 14.8 (14.3–35.1) | 60.8 (52.9–87.8) |
| manyfiles | 8.5 (4.3–11.0) | 10.0 (8.8–12.6) |

Prompt tokens cached and not cached, and tool calls, each the median for a run:

| task | Blood Lite cached | not cached | tool calls | Claude Code cached | not cached | tool calls |
|---|---|---|---|---|---|---|
| lookup | 1,579 | 50 | 1 | 33,717 | 2,408 | 2 |
| write | 2,514 | 233 | 2 | 33,745 | 2,457 | 2 |
| fix | 4,545 | 193 | 4 | 58,102 | 2,596 | 5 |
| search | 1,578 | 56 | 1 | 33,593 | 2,399 | 2 |
| rename | 2,511 | 181 | 2 | 58,484 | 2,836 | 6 |
| slow | 2,512 | 188 | 2 | 23,921 | 25 | 1 |
| bigfile | 18,722 | 7,293 | 5 | 84,769 | 15,792 | 5 |
| twobugs | 5,034 | 476 | 5 | 71,288 | 3,091 | 8 |
| spec | 5,898 | 882 | 4 | 79,087 | 3,159 | 5 |
| manyfiles | 6,983 | 1,220 | 4 | 47,747 | 4,093 | 3 |

### Cache cleared before every run

| 30 runs each | Blood Lite | Claude Code |
|---|---|---|
| passed | 30/30 | 30/30 |
| **wall time, s** | **260.5** | **797.0** |
| wall time of each repeat, s | 80 / 87 / 93 | 248 / 296 / 254 |
| of that, waiting on the model, s | 186.4 | 768.2 |
| model requests | 111 | 139 |
| prompt tokens | 179,461 | 1,916,809 |
| of which cached | 124,836 | 1,505,529 |
| of which not cached | 54,625 | 411,280 |
| output tokens | 9,807 | 29,460 |
| tool calls | 86 | 131 |

Wall time, median (range):

| task | Blood Lite, s | Claude Code, s |
|---|---|---|
| lookup | 1.5 (1.4–1.9) | 12.0 (11.9–12.7) |
| write | 3.8 (3.7–4.5) | 14.1 (14.0–14.7) |
| fix | 4.2 (4.0–4.4) | 17.1 (15.1–17.7) |
| search | 2.0 (1.6–2.4) | 12.2 (11.5–13.4) |
| rename | 3.0 (2.9–3.8) | 20.3 (19.3–20.9) |
| slow | 27.4 (26.9–28.1) | 25.2 (23.8–27.4) |
| bigfile | 9.8 (9.8–10.5) | 30.1 (28.5–30.7) |
| twobugs | 7.5 (7.3–9.3) | 25.8 (18.6–28.1) |
| spec | 20.8 (14.2–29.3) | 84.4 (73.3–123.4) |
| manyfiles | 4.6 (3.7–6.1) | 16.5 (16.4–18.1) |

Prompt tokens cached and not cached, and tool calls, each the median for a run:

| task | Blood Lite cached | not cached | tool calls | Claude Code cached | not cached | tool calls |
|---|---|---|---|---|---|---|
| lookup | 815 | 817 | 1 | 23,997 | 11,958 | 2 |
| write | 1,755 | 992 | 2 | 24,197 | 12,007 | 2 |
| fix | 3,936 | 968 | 5 | 60,450 | 12,191 | 5 |
| search | 1,689 | 833 | 2 | 12,001 | 11,949 | 1 |
| rename | 1,712 | 938 | 2 | 61,514 | 12,302 | 7 |
| slow | 1,714 | 997 | 2 | 36,490 | 12,108 | 5 |
| bigfile | 16,870 | 8,026 | 3 | 75,386 | 25,285 | 5 |
| twobugs | 4,192 | 1,249 | 5 | 74,889 | 12,740 | 8 |
| spec | 5,501 | 1,564 | 4 | 117,226 | 12,783 | 8 |
| manyfiles | 2,642 | 1,762 | 2 | 25,267 | 13,435 | 2 |

### Reading them

- **`slow` is a tie with the cache kept**: 26.2 s against 26.1 s at the median. Both models usually
  asked for the three scripts one after another. The one Claude Code run that ran them at once took
  12.6 s, the fastest either agent did that task.
- On `manyfiles` with the cache kept the ranges overlap.
- Keeping the cache matters far more to Claude Code: its total fell from 797 s to 510 s, Blood
  Lite's from 261 s to 247 s.
- Most of the time is the model's.

### Repeated runs

Runs disturbed by other work on the Mac were repeated; all repeats also passed, as had the runs they
replaced. Those are marked `"thrown": true` in the raw rows and are not in the tables: two of Blood
Lite's and six of Claude Code's with the cache kept, two and five with it cleared. Counting each
first attempt instead gives 248 s against 540 s, and 257 s against 796 s.

### Limits

- We wrote one of the contenders and the benchmark.
- One Mac, one local model, one quantisation, three repeats.
- Small one-shot tasks. It says nothing about long sessions, large repositories or hosted models.
- Memory and CPU time were not measured this time.

### Running it again

```sh
python3 -I bench/same_model.py ./blood-lite --model-file MODEL.gguf --out rows.json
```

It needs `claude` and `llama-server` on `PATH`. It is the script that made these rows, less the check
for other work on the machine, so run it on a quiet one and repeat anything disturbed.
`--stub PORT`, with `bench/replay.py` listening there, checks the plumbing with no model.
