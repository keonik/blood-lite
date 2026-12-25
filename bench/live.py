#!/usr/bin/env python3
"""Real tasks with a real model, scored by scripts. Kept apart from the replay numbers.

    BLOOD_LITE_BASE_URL=... BLOOD_LITE_MODEL=... python3 -I bench/live.py ./blood-lite [--repeats 3] [--claude] [--out FILE]

blood-lite, pi and opencode use the same model, BLOOD_LITE_MODEL on the server at BLOOD_LITE_BASE_URL
(with BLOOD_LITE_API_KEY if it wants one), behind bench/proxy.py so their requests are counted alike. --claude adds Claude Code on haiku under your own login, a
different model, to be read apart. Everything may run anything inside a throwaway directory.
"""
import argparse
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
from proxy import Proxy  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("blood_lite")
parser.add_argument("--repeats", type=int, default=3)
parser.add_argument("--claude", action="store_true")
parser.add_argument("--only", default="")
parser.add_argument("--out", default="")
args = parser.parse_args()
MODEL = os.environ["BLOOD_LITE_MODEL"]
work = os.path.realpath(tempfile.mkdtemp(prefix="bl-live-", dir="/tmp"))


def put(d, name, text):
    with open(os.path.join(d, name), "w") as f:
        f.write(text)


def py(d, *command):
    done = subprocess.run(["python3", *command], cwd=d, capture_output=True, text=True, timeout=20)
    return done.returncode, done.stdout


def has(d, name, text):
    path = os.path.join(d, name)
    return os.path.exists(path) and text in open(path).read()


FIZZ = "\n".join("FizzBuzz" if i % 15 == 0 else "Fizz" if i % 3 == 0 else "Buzz" if i % 5 == 0 else str(i) for i in range(1, 16))
TASKS = {
    "lookup": (lambda d: put(d, "config.ini", "[server]\nhost = local\nport = 8347\n"),
               "Which port does config.ini set? Answer with the number.",
               lambda d, said: "8347" in said),
    "write": (lambda d: None,
              "Create fizzbuzz.py that prints FizzBuzz for 1 to 15, one per line, and run it.",
              lambda d, said: os.path.exists(f"{d}/fizzbuzz.py") and py(d, "fizzbuzz.py")[1].strip() == FIZZ),
    "fix": (lambda d: (put(d, "calc.py", "def add(a, b):\n    return a - b\n"),
                       put(d, "test_calc.py", "from calc import add\nassert add(2, 3) == 5\nassert add(-1, 1) == 0\nprint('ok')\n")),
            "python3 test_calc.py fails. Fix the bug.",
            lambda d, said: py(d, "test_calc.py")[0] == 0 and has(d, "test_calc.py", "add(2, 3) == 5")),
    "search": (lambda d: [put(d, f"mod{i}.py", f"VALUE = {i}\n" + ("MAGIC_NUMBER = 7\n" if i == 13 else "")) for i in range(20)],
               "Which file in this directory defines MAGIC_NUMBER? Answer with the file name.",
               lambda d, said: "mod13.py" in said),
    "rename": (lambda d: (put(d, "a.py", "def old_total(x):\n    return sum(x)\n"),
                          put(d, "b.py", "from a import old_total\nprint(old_total([1, 2, 3]))\n")),
               "Rename the function old_total to total everywhere in this directory.",
               lambda d, said: py(d, "b.py")[1].strip() == "6" and not has(d, "a.py", "old_total") and not has(d, "b.py", "old_total")),
}


def command(agent, home, project, url, prompt):
    env = {"HOME": home, "PATH": os.environ["PATH"], "TERM": "xterm-256color"}
    if agent == "blood-lite":
        env.update(BLOOD_LITE_BASE_URL=url, BLOOD_LITE_MODEL=MODEL)
        return [os.path.abspath(args.blood_lite), "-p", prompt, "--permissions", "yolo"], env
    if agent == "pi":
        os.makedirs(f"{home}/.pi/agent", exist_ok=True)
        put(f"{home}/.pi/agent", "models.json", json.dumps({"providers": {"bench": {
            "baseUrl": url, "api": "openai-completions", "apiKey": "x", "models": [{"id": MODEL}]}}}))
        return ["pi", "-p", prompt, "--provider", "bench", "--model", MODEL], env
    if agent == "opencode":
        put(project, "opencode.json", json.dumps({"provider": {"bench": {"npm": "@ai-sdk/openai-compatible",
            "options": {"baseURL": url, "apiKey": "x"}, "models": {MODEL: {}}}}, "model": f"bench/{MODEL}"}))
        return ["opencode", "run", prompt], env
    return (["claude", "-p", prompt, "--model", "haiku", "--output-format", "json", "--setting-sources", "project",
             "--permission-mode", "acceptEdits", "--allowedTools", "Bash(python3:*)"],
            {k: v for k, v in os.environ.items() if k != "BLOOD_LITE_API_KEY"})


proxy = Proxy()
agents = ["blood-lite", "pi", "opencode"] + (["claude-code"] if args.claude else [])
agents = [a for a in agents if not args.only or a in args.only.split(",")]
results = []
try:
    for repeat in range(args.repeats):
        for n, (task, (setup, prompt, check)) in enumerate(TASKS.items()):
            turn = (repeat + n) % len(agents)
            for agent in agents[turn:] + agents[:turn]:
                while os.getloadavg()[1] >= 6:
                    time.sleep(20)
                base = f"{work}/{repeat}-{task}-{agent}"
                home, project = f"{base}/home", f"{base}/p"
                os.makedirs(home)
                os.makedirs(project)
                setup(project)
                cmd, env = command(agent, home, project, proxy.url, prompt)
                before = len(proxy.rows)
                began = time.time()
                try:
                    done = subprocess.run(cmd, cwd=project, env=env, capture_output=True, text=True, timeout=180,
                                          stdin=subprocess.DEVNULL)
                    said, code = done.stdout, done.returncode
                except subprocess.TimeoutExpired:
                    said, code = "", -1
                row = {"agent": agent, "task": task, "repeat": repeat, "wall_s": round(time.time() - began, 2), "exit": code}
                used = proxy.rows[before:]
                if agent == "claude-code":
                    try:
                        report = json.loads(said)
                        said, u = report.get("result", ""), report.get("usage", {})
                        row.update(requests=report.get("num_turns", 0), completion=u.get("output_tokens", 0),
                                   prompt=sum(u.get(k, 0) for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")),
                                   cached=u.get("cache_read_input_tokens", 0))
                    except ValueError:
                        said = ""
                else:
                    row.update(requests=len(used), **{k: sum(r[k] for r in used) for k in ("prompt", "completion", "cached")})
                row["passed"] = bool(check(project, said))
                results.append(row)
                print(json.dumps(row), flush=True)
                if args.out:
                    put(os.path.dirname(os.path.abspath(args.out)), os.path.basename(args.out), json.dumps(results, indent=1))
    for agent in agents:
        rows = [r for r in results if r["agent"] == agent]
        middle = lambda key: statistics.median(r.get(key, 0) for r in rows)
        print(f"{agent:12} passed {sum(r['passed'] for r in rows)}/{len(rows)}  wall {middle('wall_s'):.1f} s  "
              f"requests {middle('requests'):.0f}  prompt {middle('prompt'):.0f}  completion {middle('completion'):.0f} (medians per task)")
finally:
    proxy.shutdown()
    shutil.rmtree(work, ignore_errors=True)
