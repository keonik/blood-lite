#!/usr/bin/env python3
"""Harness overhead against the replay model: no model time, no network beyond loopback.

    python3 -I bench/turns.py ./blood-light [TURNS ...]

For each run length: time from spawn to the first request on the wire, the median gap between a
reply's end and the next request (the harness plus one `read` of a 2 KB file), and the whole run.
"""
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

binary = os.path.abspath(sys.argv[1])
here = os.path.dirname(os.path.abspath(__file__))
work = tempfile.mkdtemp(prefix="bl-turns-")
home, project = os.path.join(work, "home"), os.path.join(work, "project")
os.makedirs(home)
os.makedirs(project)
with open(os.path.join(project, "a.txt"), "w") as f:
    f.write(("x" * 63 + "\n") * 32)

try:
    for turns in [int(a) for a in sys.argv[2:]] or [1, 20, 200]:
        first, gaps, walls = [], [], []
        for n in range(10 if turns <= 20 else 3):
            script, log = os.path.join(work, "script.json"), os.path.join(work, "log.jsonl")
            with open(script, "w") as f:
                json.dump({"turns": [{"tool_calls": [{"name": "read", "arguments": {"path": "a.txt"}}], "repeat": turns},
                                     {"content": "done"}]}, f)
            server = subprocess.Popen([sys.executable, "-I", os.path.join(here, "replay.py"), script, "--log", log],
                                      stdout=subprocess.PIPE, text=True)
            port = server.stdout.readline().split()[1]
            env = {"HOME": home, "PATH": os.environ["PATH"], "BLOOD_LIGHT_BASE_URL": f"http://127.0.0.1:{port}/v1",
                   "BLOOD_LIGHT_MODEL": "replay", "BLOOD_LIGHT_CONTEXT_WINDOW": "10000000"}
            began = time.time()
            done = subprocess.run([binary, "-p", "read the file", "--max-turns", str(turns + 2)], cwd=project, env=env,
                                  capture_output=True, text=True, timeout=600)
            walls.append(time.time() - began)
            server.kill()
            server.wait()
            assert done.returncode == 0, done.stderr[-2000:]
            with open(log) as f:
                rows = [json.loads(line) for line in f]
            os.remove(log)
            assert len(rows) == turns + 1, f"{len(rows)} requests for {turns} turns"
            first.append((rows[0]["arrived"] - began) * 1000)
            gaps += [(b["arrived"] - a["sent"]) * 1000 for a, b in zip(rows, rows[1:])]
        print(f"{turns:4} turns  first request {statistics.median(first):6.1f} ms   per turn {statistics.median(gaps):6.2f} ms"
              f"   wall {statistics.median(walls):6.2f} s   last request {rows[-1]['bytes'] / 1024:.0f} KB")
finally:
    shutil.rmtree(work)
