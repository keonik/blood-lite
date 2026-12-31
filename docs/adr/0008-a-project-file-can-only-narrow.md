---
status: accepted
summary: Files that arrive with a repository can narrow what the user allows; they grant only after the user approves their exact content.
governs:
  - trust.blood
  - settings.blood
  - providers.blood
  - resources.blood
  - project_skills_tests.blood
  - main.blood
---

# A project's files can only narrow what the user allows

Whoever wrote the repository wrote its `.blood-lite` folder too. So `settings.json` there can only tighten the user's own, and `permissions.json` grants nothing until the user has read it and said yes.

## Rules

- `load_project_grants`: an approval holds for one path with one exact content. The file is read once, and those bytes are hashed, shown and applied.
- The whole file goes to the transcript, where it can be scrolled. The question stays short.
- `printable` replaces control characters, so a file cannot redraw the terminal it is shown on.
- `trusted_skills`: a project's skills are text for the model, so they need a yes too. The approval is per skills folder and covers the exact content of every `SKILL.md` in it. Files beside a `SKILL.md` are not covered: the model opens them as project files, through the gate.
- `load_project_skills` reads each file afresh. The skill cache goes by modification time and size, which a command run in the project can fake.
- `still_trusted` compares again when `/skill:name` is typed, because a `git pull` may have come between.
- `beside_own`: the user's skill wins over a project's of the same name in any case of letters, whatever the order of `skills.sources`, and the project's is reported.
- Only a terminal is asked. An RPC client that does not expect a question at the start would hang.
- `--approve` covers skills, not `permissions.json`: a flag that adds instructions must not also let commands run.
- `read_skills`: a project may drop places to look for skills, never add one, because a skill's folder becomes readable.
- `SkillPrefs.include` holds one list per file. A skill must match a pattern in every list.
- Providers come only from `~/.blood-lite/models.json`. One from a project could send the conversation or a key elsewhere. `read_catalog` gives the environment's address and key to the first provider only.
- `skill_grants` lets the model read a skill's folder. A project's skill that is really a link out of the project gets no such permission, and with skills off none does.
