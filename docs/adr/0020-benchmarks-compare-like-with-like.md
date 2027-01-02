---
status: accepted
summary: Benchmark runs see the same paths and files, and a row that cannot be measured is reported rather than dropped.
governs:
  - bench/*.py
---

# Benchmarks compare like with like

A benchmark that quietly loses a row, or gives one side different text to send, reads as a result when it is a mistake.

## Rules

- `compare.py` reports a row that cannot be measured as an error in the results.
- `replay_test.py` gives every run the same project path, because tool results name it.
- `reads.py` empties the server's log instead of deleting it, because the server keeps it open.
- `replay.py` keeps quiet about a client that drops a kept-alive connection. That is normal and not an error.
- `same_model.py` forces the same effort and sampling on both agents in its proxy, and gives every run the same project and `HOME` paths, so the system prompt stays the same from run to run.
- `same_model.py` reports the cache kept and the cache cleared apart, because they answer different questions.
