#!/usr/bin/env python3
"""Time to a usable worktree: create it, then the first `git status`.

    python3 -I bench/fork.py ./blood-lite [TRACKED IGNORED]

Builds a throwaway repository of 2 KB files (default 7500 tracked, 20000 ignored, the shape the
survey used), then alternates `git worktree add` with `blood-lite --worktree`, five rounds, medians.
The blood-lite run includes its own start-up and one model request to the replay server.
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
tracked, ignored = [int(a) for a in sys.argv[2:4]] if len(sys.argv) > 3 else (7500, 20000)
here = os.path.dirname(os.path.abspath(__file__))
work = os.path.realpath(tempfile.mkdtemp(prefix="bl-fork-"))
repo, home = os.path.join(work, "repo"), os.path.join(work, "home")
os.makedirs(home)


def git(*args, cwd=repo):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd, check=True, capture_output=True)


def timed(*command, **kwargs):
    began = time.time()
    subprocess.run(command, check=True, capture_output=True, **kwargs)
    return (time.time() - began) * 1000


try:
    for top, count in (("src", tracked), ("node_modules", ignored)):
        for i in range(count):
            folder = os.path.join(repo, top, f"d{i // 100}")
            os.makedirs(folder, exist_ok=True)
            with open(os.path.join(folder, f"f{i}"), "w") as f:
                f.write(f"{i} ".ljust(2048, "x"))
    git("init", "-q", ".")
    with open(os.path.join(repo, ".gitignore"), "w") as f:
        f.write("node_modules/\n")
    git("add", "-A")
    git("commit", "-qm", "a")
    script = os.path.join(work, "script.json")
    with open(script, "w") as f:
        json.dump({"turns": [{"content": "ok"}]}, f)
    server = subprocess.Popen([sys.executable, "-I", os.path.join(here, "replay.py"), script], stdout=subprocess.PIPE, text=True)
    env = {"HOME": home, "PATH": os.environ["PATH"], "BLOOD_LITE_MODEL": "replay",
           "BLOOD_LITE_BASE_URL": f"http://127.0.0.1:{server.stdout.readline().split()[1]}/v1"}
    times = {"git worktree add": [], "blood-lite --worktree": []}
    for n in range(5):
        for label in list(times) if n % 2 else list(times)[::-1]:
            name = f"w{n}{label[0]}"
            tree = f"{repo}.worktrees/{name}"
            if label.startswith("git"):
                create = timed("git", "worktree", "add", "-q", "-b", name, tree, cwd=repo)
            else:
                create = timed(binary, "--worktree", name, "-p", "hi", cwd=repo, env=env)
                assert os.path.exists(os.path.join(tree, "node_modules")), "the files were not cloned"
            status = timed("git", "status", "--porcelain", cwd=tree)
            times[label].append((create, status, create + status))
            git("worktree", "remove", "--force", tree)
    server.kill()
    server.wait()
    print(f"{tracked} tracked and {ignored} ignored files of 2 KB, median of 5")
    for label, rows in times.items():
        create, status, total = (statistics.median(column) for column in zip(*rows))
        print(f"{label:22} create {create:6.0f} ms   first status {status:6.0f} ms   usable {total:6.0f} ms")
finally:
    shutil.rmtree(work)
