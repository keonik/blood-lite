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
how either agent behaves on a hosted API.** Run on 28 and 29 December 2026, US Eastern time (EST),
on one Apple M4 Max, 128 GB (16 cores, macOS 27.3.1).

These numbers belong to Blood Lite build 4fdf304. They were measured before the later change to how
Blood Lite runs `bash` calls, and have not been rerun since.

| | |
|---|---|
| Blood Lite | 4fdf304, built with Blood 0.0.22 |
| Claude Code | 2.1.358 |
| model | `qwen4-35b-a3b`: unsloth/Qwen4-35B-A3B-GGUF at 3260a77, UD-Q4_K_M |
| server | llama-server, llama.cpp build 13368 (7b923e60a), one slot, 131,072 context |
| effort | `low`, forced on both |
| sampling | temperature 1.0, top_p 0.95, top_k 20, min_p 0, no penalties, 8,192 reply tokens, forced on both |

Blood Lite used the server's `/v1/chat/completions` and Claude Code its `/v1/messages`, through one
counting proxy. Claude Code had an empty config directory, a dummy
key and no login.

**The harness for this run is not published yet**, so these numbers cannot be reproduced from this
repository. The raw rows are.

**Effort was forced to `low`** because Claude Code sends `output_config.effort: high`, which
llama-server applies over the server-side setting, while Blood Lite sends no effort by default.
Unforced, the two would not have run alike. `low` rather than `high` was our choice, to keep runs
short on a local model. **The model was not chosen by testing models against each other**: it was the
newest mixture-of-experts coding model we found that fitted the machine.

Ten tasks, three times each, agent order rotated, each checked by a script. They are short one-shot
chores: look up a value, write and run a script, fix a one-line bug, find a definition, rename a
function, run three slow scripts, fix a bug in a 400-function file, fix two bugs across modules,
implement a short spec, edit 30 files. The slow-scripts and 30-file tasks were put in as places Blood
Lite might lose. None of this covers long sessions or large repositories.

### Totals over 30 runs each

| | Blood Lite | Claude Code |
|---|---|---|
| passed | 30/30 | 30/30 |
| wall time, s | 241 | 907 |
| model requests | 110 | 140 |
| prompt tokens | 236,508 | 1,946,822 |
| of which cached | 167,132 | 1,517,636 |
| output tokens | 6,960 | 32,099 |
| agent CPU, s | 1.6 | 8.3 |
| model server CPU, s | 372 | 1,912 |

Money cost: none, the model is local.

Success is a tie. Blood Lite has the lower median on wall time, tokens, memory and CPU on every
task. A gap under 10% would be a tie; there is none in the tables below. On `slow` the ranges
overlap: Claude Code's fastest run (24.8 s) beat all of Blood Lite's, so call that task
undecided on time.

### Wall time: median (range)

| task | Blood Lite, s | Claude Code, s | lower median |
|---|---|---|---|
| lookup | 1.5 (1.5–1.8) | 12.9 (12.9–14.0) | Blood Lite |
| write | 3.8 (3.8–4.5) | 14.9 (14.5–15.7) | Blood Lite |
| fix | 3.9 (3.6–4.2) | 17.1 (16.8–21.6) | Blood Lite |
| search | 1.9 (1.5–2.3) | 13.6 (12.7–14.3) | Blood Lite |
| rename | 3.8 (3.1–6.1) | 28.1 (27.2–30.9) | Blood Lite |
| slow | 26.5 (26.2–26.5) | 37.6 (24.8–38.6) | Blood Lite, ranges overlap |
| bigfile | 16.8 (15.5–19.2) | 39.2 (24.1–44.6) | Blood Lite |
| twobugs | 7.0 (6.3–7.3) | 25.3 (24.9–31.2) | Blood Lite |
| spec | 8.2 (7.4–8.9) | 65.6 (37.9–82.7) | Blood Lite |
| manyfiles | 5.3 (5.1–7.7) | 28.2 (27.4–107.3) | Blood Lite |

### Prompt tokens

| task | Blood Lite, tokens | Claude Code, tokens | lower median |
|---|---|---|---|
| lookup | 1,475 (1,458–1,475) | 36,262 (36,168–36,368) | Blood Lite |
| write | 2,535 (2,535–2,535) | 36,529 (36,475–36,633) | Blood Lite |
| fix | 4,549 (4,244–4,600) | 61,507 (61,426–87,189) | Blood Lite |
| search | 1,507 (1,473–2,306) | 36,286 (36,256–36,387) | Blood Lite |
| rename | 3,294 (2,379–5,168) | 88,561 (63,840–90,156) | Blood Lite |
| slow | 1,513 (1,501–1,525) | 24,280 (24,217–37,118) | Blood Lite |
| bigfile | 45,396 (40,464–59,771) | 125,381 (104,962–125,606) | Blood Lite |
| twobugs | 5,237 (5,219–5,304) | 64,085 (63,892–87,900) | Blood Lite |
| spec | 4,111 (3,816–4,747) | 67,979 (50,737–116,158) | Blood Lite |
| manyfiles | 6,097 (4,122–6,152) | 69,148 (54,852–150,464) | Blood Lite |

### Prompt tokens not served from cache

| task | Blood Lite, tokens | Claude Code, tokens | lower median |
|---|---|---|---|
| lookup | 734 (730–737) | 12,033 (12,025–12,045) | Blood Lite |
| write | 809 (809–809) | 12,090 (12,090–12,090) | Blood Lite |
| fix | 910 (838–917) | 12,316 (12,311–12,327) | Blood Lite |
| search | 745 (729–755) | 12,056 (12,032–12,146) | Blood Lite |
| rename | 865 (825–1,061) | 12,656 (12,644–12,743) | Blood Lite |
| slow | 761 (755–789) | 12,156 (12,022–12,302) | Blood Lite |
| bigfile | 14,468 (12,909–14,657) | 33,691 (13,278–33,763) | Blood Lite, ranges overlap |
| twobugs | 1,228 (1,222–1,252) | 13,124 (12,841–13,141) | Blood Lite |
| spec | 900 (880–1,096) | 12,877 (12,550–14,363) | Blood Lite |
| manyfiles | 2,044 (1,898–2,244) | 14,720 (14,645–20,109) | Blood Lite |

### Output tokens

| task | Blood Lite, tokens | Claude Code, tokens | lower median |
|---|---|---|---|
| lookup | 42 (32–45) | 163 (125–243) | Blood Lite |
| write | 196 (188–240) | 304 (272–357) | Blood Lite |
| fix | 191 (177–214) | 423 (408–723) | Blood Lite |
| search | 64 (48–102) | 211 (149–262) | Blood Lite |
| rename | 186 (149–331) | 1,158 (1,102–1,361) | Blood Lite |
| slow | 105 (86–109) | 280 (205–419) | Blood Lite |
| bigfile | 282 (277–444) | 762 (641–837) | Blood Lite |
| twobugs | 382 (338–409) | 966 (932–1,254) | Blood Lite |
| spec | 487 (450–549) | 3,699 (1,615–4,970) | Blood Lite |
| manyfiles | 225 (213–399) | 1,057 (997–6,204) | Blood Lite |

### Peak memory of the agent and everything under it

Sampled every 100 ms, so it includes the scripts the agent ran and can miss a very short one.

| task | Blood Lite, MB | Claude Code, MB | lower median |
|---|---|---|---|
| lookup | 4.9 (4.8–4.9) | 144.6 (144.1–144.9) | Blood Lite |
| write | 4.9 (4.9–5.0) | 145.0 (145.0–145.1) | Blood Lite |
| fix | 5.1 (5.0–16.8) | 158.4 (146.8–158.8) | Blood Lite |
| search | 4.9 (4.9–4.9) | 144.2 (143.8–144.5) | Blood Lite |
| rename | 5.0 (4.9–5.5) | 147.2 (146.4–147.7) | Blood Lite |
| slow | 18.7 (18.6–19.0) | 159.3 (158.3–185.4) | Blood Lite |
| bigfile | 5.7 (5.6–5.8) | 148.6 (148.0–163.7) | Blood Lite |
| twobugs | 5.1 (5.1–5.3) | 146.6 (146.4–147.5) | Blood Lite |
| spec | 15.5 (5.0–17.1) | 149.6 (148.9–163.3) | Blood Lite |
| manyfiles | 5.0 (5.0–7.0) | 148.4 (145.8–154.1) | Blood Lite |

### Agent CPU time

The agent's and that of the children it waited for. The model server is not in it.

| task | Blood Lite, s | Claude Code, s | lower median |
|---|---|---|---|
| lookup | 0.011 (0.010–0.012) | 0.161 (0.150–0.169) | Blood Lite |
| write | 0.031 (0.029–0.032) | 0.168 (0.165–0.172) | Blood Lite |
| fix | 0.056 (0.037–0.059) | 0.221 (0.214–0.263) | Blood Lite |
| search | 0.015 (0.012–0.020) | 0.167 (0.165–0.167) | Blood Lite |
| rename | 0.041 (0.039–0.052) | 0.330 (0.280–0.350) | Blood Lite |
| slow | 0.150 (0.104–0.157) | 0.261 (0.252–0.384) | Blood Lite |
| bigfile | 0.082 (0.079–0.084) | 0.258 (0.253–0.323) | Blood Lite |
| twobugs | 0.070 (0.067–0.073) | 0.287 (0.278–0.317) | Blood Lite |
| spec | 0.051 (0.042–0.058) | 0.442 (0.305–0.574) | Blood Lite |
| manyfiles | 0.053 (0.035–0.067) | 0.285 (0.260–0.672) | Blood Lite |

The model server, measured apart, held 26–30 GB resident.

### Why the gap, and what limits it

Claude Code's requests are much larger (compare the uncached prompt tokens on `lookup`), and a local
server has to process them on this machine. The server's prompt cache was erased before every run,
so each run pays the whole prompt once. In a warm session, or on a hosted API with prompt caching,
the time gap could be far smaller. We did not measure that.

### Conditions

- The machine was shared. Runs went one at a time under a lock, starting with a 1-minute load under
  6 (2.8–5.8 at the start of the kept runs); light work elsewhere could run alongside.
- They came in three stretches, times in US Eastern (EST): 48 runs on 28 December from 06:20, one
  on 28 December at 14:10, and 11 on 29 December from 06:22. All used the same binaries, weights and settings.
- **Two runs were thrown away and repeated**, both Claude Code, because load passed 8 during them:
  `rename` (25 s) and `manyfiles` (94 s). We cannot say how much of that load was the run's own.
  Their answers were not checked, so 30/30 is of the kept runs. Keeping their times would not
  have changed which agent has the lower median.
- Raw rows: [local.json](../bench/results/local.json). Home directory paths are shortened to `~`.
- One machine, one model, one quantisation, three repeats. We wrote one of the contenders and the
  benchmark.
