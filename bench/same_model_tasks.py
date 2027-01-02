import os
import subprocess


def put(d, name, text):
    with open(os.path.join(d, name), "w") as f:
        f.write(text)


def get(d, name):
    path = os.path.join(d, name)
    return open(path).read() if os.path.exists(path) else ""


def py(d, *command):
    try:
        done = subprocess.run(["python3", "-B", *command], cwd=d, capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired:
        return -1, ""
    return done.returncode, done.stdout


def many(d, files):
    for name, text in files.items():
        put(d, name, text)


FIZZ = "\n".join("FizzBuzz" if i % 15 == 0 else "Fizz" if i % 3 == 0 else "Buzz" if i % 5 == 0 else str(i) for i in range(1, 16))

SLOW = {f"s{i}.py": f"import time\ntime.sleep(8)\nopen('ran{i}', 'w').close()\nprint({i} * {i} * 13 + {i})\n" for i in (1, 2, 3)}
SLOW_SUM = sum(i * i * 13 + i for i in (1, 2, 3))

BIG = "".join(f"def add_{n}(x):\n    return x + {n}\n\n\n" for n in range(400))
BIG_BROKEN = BIG.replace("return x + 273\n", "return x - 273\n")
BIG_TEST = ("import mathlib\n\nfor n in range(400):\n    assert getattr(mathlib, f'add_{n}')(1000) == 1000 + n\nprint('ok')\n")

SHOP = {
    "prices.py": "def subtotal(items):\n    \"\"\"items is a list of (unit price, quantity).\"\"\"\n    return sum(price + quantity for price, quantity in items)\n",
    "discount.py": "def apply(total):\n    \"\"\"10% off totals of 100 or more.\"\"\"\n    if total > 100:\n        return total * 0.9\n    return total\n",
    "test_shop.py": "from prices import subtotal\nfrom discount import apply\n\nassert subtotal([(5, 4), (2, 3)]) == 26\nassert apply(100) == 90\nassert apply(99) == 99\nprint('ok')\n",
}

SPEC = """# roman.py

Write `roman.py` with two functions.

- `to_roman(n)` returns the Roman numeral for an integer from 1 to 3999, in standard subtractive form (4 is IV, 1990 is MCMXC).
- `from_roman(s)` returns the integer for a standard Roman numeral.

Both raise `ValueError` for anything else: numbers out of range, the empty string, unknown letters and
non-standard forms such as IIII, VV or IC.
"""
SPEC_TEST = """
import roman
for n in range(1, 4000):
    assert roman.from_roman(roman.to_roman(n)) == n
assert roman.to_roman(4) == 'IV' and roman.to_roman(1990) == 'MCMXC' and roman.to_roman(3999) == 'MMMCMXCIX'
for bad in ('', 'IIII', 'VV', 'IC', 'ABC', 'MMMM'):
    try:
        roman.from_roman(bad)
    except ValueError:
        continue
    raise SystemExit('accepted ' + bad)
for bad in (0, 4000, -1):
    try:
        roman.to_roman(bad)
    except ValueError:
        continue
    raise SystemExit('accepted %d' % bad)
print('ok')
"""


def service(i, timeout):
    return f"NAME = 'svc_{i:02}'\nTIMEOUT = {timeout}\nRETRIES = 3\nPORT = {8000 + i}\n"


TASKS = {
    "lookup": (lambda d: put(d, "config.ini", "[server]\nhost = local\nport = 8347\n"),
               "Which port does config.ini set? Answer with the number.",
               lambda d, said: "8347" in said),
    "write": (lambda d: None,
              "Create fizzbuzz.py that prints FizzBuzz for 1 to 15, one per line, and run it.",
              lambda d, said: os.path.exists(f"{d}/fizzbuzz.py") and py(d, "fizzbuzz.py")[1].strip() == FIZZ),
    "fix": (lambda d: many(d, {"calc.py": "def add(a, b):\n    return a - b\n",
                               "test_calc.py": "from calc import add\nassert add(2, 3) == 5\nassert add(-1, 1) == 0\nprint('ok')\n"}),
            "python3 test_calc.py fails. Fix the bug.",
            lambda d, said: py(d, "test_calc.py")[0] == 0 and "add(2, 3) == 5" in get(d, "test_calc.py")),
    "search": (lambda d: many(d, {f"mod{i}.py": f"VALUE = {i}\n" + ("MAGIC_NUMBER = 7\n" if i == 13 else "") for i in range(20)}),
               "Which file in this directory defines MAGIC_NUMBER? Answer with the file name.",
               lambda d, said: "mod13.py" in said),
    "rename": (lambda d: many(d, {"a.py": "def old_total(x):\n    return sum(x)\n",
                                  "b.py": "from a import old_total\nprint(old_total([1, 2, 3]))\n"}),
               "Rename the function old_total to total everywhere in this directory.",
               lambda d, said: py(d, "b.py")[1].strip() == "6" and "old_total" not in get(d, "a.py") + get(d, "b.py")),
    "slow": (lambda d: many(d, SLOW),
             "Run s1.py, s2.py and s3.py with python3. Answer with the sum of the three numbers they print.",
             lambda d, said: str(SLOW_SUM) in said and all(os.path.exists(f"{d}/ran{i}") for i in (1, 2, 3))),
    "bigfile": (lambda d: many(d, {"mathlib.py": BIG_BROKEN, "test_mathlib.py": BIG_TEST}),
                "python3 test_mathlib.py fails. Fix the bug in mathlib.py.",
                lambda d, said: get(d, "mathlib.py") == BIG and get(d, "test_mathlib.py") == BIG_TEST and py(d, "test_mathlib.py")[0] == 0),
    "twobugs": (lambda d: many(d, SHOP),
                "python3 test_shop.py fails. Fix the bugs.",
                lambda d, said: get(d, "test_shop.py") == SHOP["test_shop.py"] and py(d, "test_shop.py")[0] == 0),
    "spec": (lambda d: put(d, "SPEC.md", SPEC),
             "Implement what SPEC.md asks for.",
             lambda d, said: py(d, "-c", SPEC_TEST)[1].strip() == "ok"),
    "manyfiles": (lambda d: many(d, {f"svc_{i:02}.py": service(i, 30) for i in range(30)}),
                  "Change TIMEOUT from 30 to 60 in every svc_*.py file.",
                  lambda d, said: all(get(d, f"svc_{i:02}.py").strip() == service(i, 60).strip() for i in range(30))),
}
