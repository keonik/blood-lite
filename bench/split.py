#!/usr/bin/env python3
"""A real model on a task that should gain from children, with and without them.

    python3 -I bench/split.py ./blood-lite [--runs 5] [--model NAME]

Four unrelated modules of about 25 KB each hold one bug each. One run asks for one child per
module; the other has the tool switched off. A run is right when all four checks pass with the
checker put back as it was. It uses your HOME, so your models.json and key.
The check is also allowed with `2>&1`, which models like to add: a refusal costs turns, and a rule
with a redirection matches only itself.
"""
import argparse
import os
import random
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

parser = argparse.ArgumentParser()
parser.add_argument("blood_lite")
parser.add_argument("--runs", type=int, default=5)
parser.add_argument("--model", default="")
args = parser.parse_args()

TARGETS = {
    "billing": ('''def invoice_total(lines, discount_percent):
    """The sum of quantity * price over (quantity, price) lines, less the discount percent."""
    total = sum(quantity * price for quantity, price in lines)
    return round(total - discount_percent, 2)
''', "assert billing.invoice_total([(2, 50.0), (1, 100.0)], 10) == 180.0"),
    "schedule": ('''def overlaps(first, second):
    """Whether two half-open (start, end) intervals share any time."""
    return first[0] <= second[1] and second[0] <= first[1]
''', "assert not schedule.overlaps((1, 2), (2, 3)) and schedule.overlaps((1, 3), (2, 4))"),
    "inventory": ('''def restock(stock, floor):
    """The names whose count is below floor, lowest count first, ties by name."""
    return sorted((name for name in stock if stock[name] <= floor), key=lambda name: (stock[name], name))
''', "assert inventory.restock({'b': 1, 'a': 1, 'c': 5, 'd': 0}, 5) == ['d', 'a', 'b']"),
    "textutil": ('''def initials(name):
    """The first letter of each word, upper-cased and joined; empty words are skipped."""
    return "".join(word[0].upper() for word in name.split(" "))
''', "assert textutil.initials('ada  king lovelace') == 'AKL'"),
}

CHECK = "import sys\n\nname = sys.argv[1]\nmodule = __import__(name)\nglobals()[name] = module\n" + "".join(
    f"if name == {name!r}:\n    {test}\n" for name, (_, test) in TARGETS.items()) + "print(name, 'ok')\n"


def filler(seed, count):
    """Correct, unremarkable functions to read past."""
    rng = random.Random(seed)
    nouns = ["order", "batch", "entry", "record", "parcel", "ticket", "account", "shelf", "slot", "label"]
    verbs = ["scale", "shift", "clamp", "pick", "count", "merge", "trim", "rank"]
    out = []
    for i in range(count):
        noun, verb, k = rng.choice(nouns), rng.choice(verbs), rng.randint(2, 97)
        out.append(f'''def {verb}_{noun}_{i}(values, limit={k}):
    """Keep the {noun} values under the limit and {verb} them by {k}."""
    kept = [value for value in values if value < limit]
    return [value * {k} for value in kept]
''')
    return out


def build(root):
    for seed, (name, (target, _)) in enumerate(TARGETS.items()):
        parts = filler(seed, 110)
        parts.insert(30 + seed * 17, target)
        with open(f"{root}/{name}.py", "w") as f:
            f.write("\n\n".join(parts))
    with open(f"{root}/check.py", "w") as f:
        f.write(CHECK)


TASK = ("Each of billing.py, schedule.py, inventory.py and textutil.py has one bug, shown by "
        "`python3 check.py NAME` where NAME is the module. Fix all four so every check passes. Change nothing else.")
SPLIT = (" Do not read any file yourself. Your first and only tool call must be `agent`, with four tasks, "
         "one per module, each naming its file and its check command.")


def one(split):
    root = os.path.realpath(tempfile.mkdtemp(prefix="bl-split-", dir="/tmp"))
    try:
        build(root)
        argv = [os.path.abspath(args.blood_lite), "-p", TASK + (SPLIT if split else ""), "--permissions", "auto",
                "--allow-bash", "python3 check.py", "--skills", "off", "--no-context-files"]
        for name in TARGETS:
            argv += ["--allow-bash", f"python3 check.py {name} 2>&1"]
        if not split:
            argv += ["--subagents", "off"]
        if args.model:
            argv += ["--model", args.model]
        began = time.time()
        try:
            done = subprocess.run(argv, cwd=root, capture_output=True, text=True, timeout=900, stdin=subprocess.DEVNULL)
            code, errors = done.returncode, done.stderr
        except subprocess.TimeoutExpired:
            code, errors = -1, ""
        took = time.time() - began
        with open(f"{root}/check.py", "w") as f:
            f.write(CHECK)
        passed = sum(subprocess.run([sys.executable, "-B", "check.py", name], cwd=root, capture_output=True,
                                    timeout=30).returncode == 0 for name in TARGETS)
        used = re.findall(r"tokens (\d+) prompt(?: \((\d+) cached\))?, (\d+) completion", errors)
        prompt, cached, completion = (int(x or 0) for x in used[-1]) if used else (0, 0, 0)
        session = re.search(r"session (\S+)", errors)
        return {"seconds": took, "exit": code, "passed": passed, "prompt": prompt, "cached": cached,
                "completion": completion, "children": errors.count("-> agent "),
                "denied": errors.count("blood-lite: denied"), "session": session.group(1) if session else ""}
    finally:
        shutil.rmtree(root, ignore_errors=True)


results = {True: [], False: []}
for n in range(args.runs):
    for split in ((True, False) if n % 2 == 0 else (False, True)):
        got = one(split)
        results[split].append(got)
        load = os.getloadavg()[0]
        print(f"run {n + 1} {'children' if split else 'alone':9} {got['seconds']:7.1f} s  prompt {got['prompt']:7} "
              f"(cached {got['cached']:7}) out {got['completion']:6}  right {got['passed']}/4  exit {got['exit']}  "
              f"agent calls {got['children']}  denied {got['denied']}  load {load:.1f}  {got['session']}", flush=True)
for split, rows in results.items():
    median = {key: statistics.median(r[key] for r in rows) for key in ("seconds", "prompt", "cached", "completion")}
    print(f"{'children' if split else 'alone':9} median {median['seconds']:.1f} s, {median['prompt']:.0f} prompt "
          f"({median['cached']:.0f} cached), {median['completion']:.0f} completion; "
          f"all four right in {sum(r['passed'] == 4 for r in rows)}/{len(rows)}; "
          f"time range {min(r['seconds'] for r in rows):.1f}-{max(r['seconds'] for r in rows):.1f} s")
