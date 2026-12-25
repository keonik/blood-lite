#!/usr/bin/env python3
"""Time to run one reply's ten `read` calls, for one or more binaries, alternating.

    python3 -I bench/reads.py ./blood-light [OTHER ...]

The time is from the end of the reply to the next request, so it includes the gate, the reads and
the session writes.
"""
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile

binaries = [os.path.abspath(b) for b in sys.argv[1:]]
here = os.path.dirname(os.path.abspath(__file__))
work = tempfile.mkdtemp(prefix="bl-reads-")
try:
    for label, lines in (("2 KB", 32), ("50 KB", 790)):
        project, home = os.path.join(work, label.replace(" ", "")), os.path.join(work, "home")
        os.makedirs(project)
        os.makedirs(home, exist_ok=True)
        for i in range(10):
            with open(os.path.join(project, f"f{i}"), "w") as f:
                f.write(("x" * 63 + "\n") * lines)
        script, log = os.path.join(work, "script.json"), os.path.join(work, "log.jsonl")
        with open(script, "w") as f:
            json.dump({"turns": [{"tool_calls": [{"name": "read", "arguments": {"path": f"f{i}"}} for i in range(10)]},
                                 {"content": "done"}]}, f)
        server = subprocess.Popen([sys.executable, "-I", os.path.join(here, "replay.py"), script, "--log", log],
                                  stdout=subprocess.PIPE, text=True)
        port = server.stdout.readline().split()[1]
        env = {"HOME": home, "PATH": os.environ["PATH"], "BLOOD_LIGHT_BASE_URL": f"http://127.0.0.1:{port}/v1",
               "BLOOD_LIGHT_MODEL": "replay", "BLOOD_LIGHT_CONTEXT_WINDOW": "10000000"}
        gaps = {b: [] for b in binaries}
        for n in range(30):
            for b in binaries if n % 2 else binaries[::-1]:
                subprocess.run([b, "-p", "read them"], cwd=project, env=env, check=True, capture_output=True)
                with open(log) as f:
                    rows = [json.loads(line) for line in f]
                os.truncate(log, 0)  # the server keeps it open
                gaps[b].append((rows[1]["arrived"] - rows[0]["sent"]) * 1000)
        server.kill()
        server.wait()
        for b in binaries:
            print(f"10 reads of {label:5}  {os.path.basename(b):18} median {statistics.median(gaps[b]):6.2f} ms")
finally:
    shutil.rmtree(work)
