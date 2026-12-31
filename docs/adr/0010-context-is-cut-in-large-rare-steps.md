---
status: accepted
summary: History is cut at three quarters of the window down to half, because every cut throws away the model server's prompt cache.
governs:
  - context.blood
  - settings.blood
  - images.blood
  - model.blood
  - main.blood
  - resources.blood
  - cache_tests.blood
  - context_tests.blood
---

# Context is cut in large, rare steps

A model server caches the start of a prompt. Each request must extend the one before byte for byte, and rewriting history loses the cache from that point on. So history is cut at three quarters full (`trim_at`), down to half (`trim_to`).

## Rules

- Old tool outputs become stubs first; only then does the model summarise. Messages are rewritten in place or replaced from the front up to a `tail_start`, so no call loses its result.
- `KEEP_STEPS`: the last three model requests and their results are never made into stubs.
- `stub_text` keeps both ends of an output, because totals, errors and exit codes come last.
- `compaction_cut` keeps as many recent steps as fit in half of `trim_at`, and at least one.
- `Meter.estimate` holds the measured rate between 2 and 6 bytes a token: a tiny request is mostly chat template, which skews it.
- Pictures are the exception: `drop_pictures` may take one from the last three steps. See ADR 0023.
- `IMAGE_BYTES` is about a thousand tokens. A picture costs what its pixels cost, not what its base64 weighs.
- `IMAGE_LIMIT` and `IMAGE_SIDE` are pi's limits: 3.4 MB of file is 4.5 MB of base64.
- Only a skill's name, or its name and description, is always sent. The model reads the rest when it needs it.
- The size limits in `cache_tests.blood` are a budget for what every request carries, at about four bytes a token. Raise one only on purpose. `SkillPrompt.Names` is the default for the same reason: a few hundred tokens for dozens of skills.
- The trim test in `cache_tests.blood` uses a 5,000 token window, where stubs alone would stop between half and three quarters.
- `reply_limit` gives a reply at most a quarter of the window, so a small one keeps room for the history.
- `CONTEXT_FILES_CAP`: context files get at most one byte for each token of the window, which is about a quarter of a small one.
