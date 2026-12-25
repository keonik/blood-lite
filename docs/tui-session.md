# A Blood Light session

Text captures of the full-screen interface in a 100x32 pseudo-terminal on `local/chat`, 2026-12-25.

### A permission prompt

```text
Blood Light. Grab yourself a Blood Light.
blood-light: session 20261225-050728-083563
blood-light: permissions ask

> Use bash to run: seq 8 . Then read notes.txt with the read tool. Then answer in one short
sentence.
$ seq 8
  ...
blood-light: allow seq 8
  (ask mode asks before every command)
  [y]es / [n]o / [a]lways allow 'seq'?
╭──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ask Blood Light                                                                                   │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯
y yes | n no | a always | Esc stop
local/chat | ask | ctx 0% of 262k | 20261225-050728-083563
```

### Tool calls with folded output, then the answer

```text
Blood Light. Grab yourself a Blood Light.
blood-light: session 20261225-050728-083563
blood-light: permissions ask

> Use bash to run: seq 8 . Then read notes.txt with the read tool. Then answer in one short
sentence.
$ seq 8
  ... 4 earlier lines (Ctrl+O)
  5
  6
  7
  8
  [exit code 0]
read notes.txt
  alpha
  bravo
  charlie
The sequence from 1 to 8 is 1,2,3,4,5,6,7,8, and the notes contain three lines: alpha, bravo, and
charlie.
╭──────────────────────────────────────────────────────────────────────────────────────────────────╮
│ask Blood Light                                                                                   │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯
Enter sends | Shift+Enter newline | /help
local/chat | ask | ctx 0% of 262k | 20261225-050728-083563
```

### The command menu

```text
Blood Light. Grab yourself a Blood Light.
blood-light: session 20261225-050728-083563
blood-light: permissions ask

> Use bash to run: seq 8 . Then read notes.txt with the read tool. Then answer in one short
sentence.
$ seq 8
  ... 4 earlier lines (Ctrl+O)
  5
  6
  7
  8
  [exit code 0]
read notes.txt
  alpha
  bravo
  charlie
The sequence from 1 to 8 is 1,2,3,4,5,6,7,8, and the notes contain three lines: alpha, bravo, and
charlie.
  /resume  list sessions, or continue one: /resume ID
╭──────────────────────────────────────────────────────────────────────────────────────────────────╮
│/re                                                                                               │
╰──────────────────────────────────────────────────────────────────────────────────────────────────╯
Enter sends | Shift+Enter newline | /help
local/chat | ask | ctx 0% of 262k | 20261225-050728-083563
```

