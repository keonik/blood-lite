#!/usr/bin/env python3
"""Child agents on the replay model: Blood Lite's `agent` against pi's subagent example.

    python3 -I bench/children.py ./blood-lite [--pi-example DIR] [--runs 5] [--counts 1,10,25]

The parent asks for N children in one call, each child answers at once, the parent finishes. The
server holds every reply for `--hold` ms, so the children are all alive together. Up to 16 run at
once in both; pi's example is copied with its two limits raised to match (they are 4 and 8).
Memory is the most resident MB of the whole process tree, start the time from the parent's call
until the last child's request arrives, and total the wall time less the three held replies.
"""
import argparse
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

parser = argparse.ArgumentParser()
parser.add_argument("blood_lite")
parser.add_argument("--pi-example", default="")
parser.add_argument("--runs", type=int, default=5)
parser.add_argument("--counts", default="1,10,25")
parser.add_argument("--hold", type=int, default=2000)
args = parser.parse_args()
here = os.path.dirname(os.path.abspath(__file__))
AT_ONCE = 16


def tree_mb(root):
    out = subprocess.run(["ps", "-axo", "pid=,ppid=,rss="], capture_output=True, text=True).stdout.split("\n")
    rows = [tuple(map(int, line.split())) for line in out if line]
    found = {root}
    while True:
        more = {pid for pid, ppid, _ in rows if ppid in found} - found
        if not more:
            break
        found |= more
    return sum(rss for pid, _, rss in rows if pid in found) / 1024


def setup_pi(home, url):
    os.makedirs(f"{home}/.pi/agent/extensions/subagent")
    os.makedirs(f"{home}/.pi/agent/agents")
    with open(f"{home}/.pi/agent/models.json", "w") as f:
        json.dump({"providers": {"replay": {"baseUrl": url + "/v1", "api": "openai-completions", "apiKey": "x",
                                            "models": [{"id": "replay"}]}}}, f)
    with open(f"{home}/.pi/agent/settings.json", "w") as f:
        json.dump({"defaultProvider": "replay", "defaultModel": "replay"}, f)
    for name in ("index.ts", "agents.ts"):
        with open(f"{args.pi_example}/{name}") as f:
            text = f.read()
        text = re.sub(r"MAX_PARALLEL_TASKS = \d+", "MAX_PARALLEL_TASKS = 64", text)
        text = re.sub(r"MAX_CONCURRENCY = \d+", f"MAX_CONCURRENCY = {AT_ONCE}", text)
        with open(f"{home}/.pi/agent/extensions/subagent/{name}", "w") as f:
            f.write(text)
    with open(f"{args.pi_example}/agents/worker.md") as f:
        worker = "".join(line for line in f if not line.startswith("model:"))
    with open(f"{home}/.pi/agent/agents/worker.md", "w") as f:
        f.write(worker)


def one(who, count):
    work = os.path.realpath(tempfile.mkdtemp(prefix="bl-kids-", dir="/tmp"))
    home, project, log = f"{work}/home", f"{work}/p", f"{work}/log.jsonl"
    os.makedirs(home)
    os.makedirs(project)
    tasks = [f"CHILD {i}" for i in range(count)]
    if who == "pi":
        call = {"name": "subagent", "arguments": {"tasks": [{"agent": "worker", "task": t} for t in tasks]}}
    else:
        call = {"name": "agent", "arguments": {"tasks": tasks}}
    script = {"turns": [{"tool_calls": [call]}, {"content": "done"}], "first_ms": args.hold,
              "branches": [{"user_has": "CHILD", "turns": [{"content": "ok"}]}]}
    with open(f"{work}/script.json", "w") as f:
        json.dump(script, f)
    server = subprocess.Popen([sys.executable, "-I", f"{here}/replay.py", f"{work}/script.json", "--log", log],
                              stdout=subprocess.PIPE, text=True)
    url = f"http://127.0.0.1:{server.stdout.readline().split()[1]}"
    env = {"HOME": home, "PATH": os.environ["PATH"], "TERM": "xterm-256color"}
    if who == "pi":
        setup_pi(home, url)
        argv = ["pi", "-p", "do the task", "--provider", "replay", "--model", "replay"]
    else:
        env.update({"BLOOD_LITE_BASE_URL": url + "/v1", "BLOOD_LITE_MODEL": "replay"})
        argv = [os.path.abspath(args.blood_lite), "-p", "do the task", "--permissions", "yolo",
                "--subagents", f"total={count},at_once={AT_ONCE}"]
    try:
        began = time.time()
        proc = subprocess.Popen(argv, cwd=project, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.PIPE, start_new_session=True)
        peak = 0.0
        while proc.poll() is None:
            peak = max(peak, tree_mb(proc.pid))
            if time.time() - began > 300:
                proc.kill()
            time.sleep(0.05)
        total = time.time() - began
        errors = proc.stderr.read().decode(errors="replace")
        with open(log) as f:
            rows = [json.loads(line) for line in f]
        if proc.returncode != 0 or len(rows) != count + 2:
            raise RuntimeError(f"{who} {count}: exit {proc.returncode}, {len(rows)} requests: {errors[-500:]}")
        rows.sort(key=lambda r: r["arrived"])
        # The children's first batch goes at once; with more than AT_ONCE the rest wait their turn.
        started = rows[count]["arrived"] - (rows[0]["arrived"] + args.hold / 1000)
        rounds = 2 + -(-count // AT_ONCE)
        return peak, started, total - rounds * args.hold / 1000, rows[0]["bytes"]
    finally:
        server.kill()
        server.wait()
        shutil.rmtree(work, ignore_errors=True)


who_all = ["blood-lite"] + (["pi"] if args.pi_example else [])
print(f"{'':12}{'children':>9}{'peak MB':>10}{'last start s':>14}{'total s':>10}")
for count in map(int, args.counts.split(",")):
    for who in who_all:
        got = [one(who, count) for _ in range(args.runs)]
        peak, started, total = (statistics.median(run[i] for run in got) for i in range(3))
        print(f"{who:12}{count:>9}{peak:>10.1f}{started:>14.2f}{total:>10.2f}", flush=True)
