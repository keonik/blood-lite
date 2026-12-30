---
status: accepted
summary: Child agents run in the parent's process under the parent's policy, with only read, write, edit and bash.
governs:
  - subagents.blood
  - model.blood
  - permissions.blood
---

# Child agents have no rights of their own

A child could be a way round the permission gate, so it gets nothing the parent lacks. It runs in the parent's process, its calls go through the parent's policy, hooks and prompts, and it is offered only `read`, `write`, `edit` and `bash`, so it cannot start children.

## Rules

- `run_children`: model requests go out together, but tools run one at a time in child order, so two children never write at once.
- `child_call`: an "always" answered for a child is the person's answer, so it is recorded in the parent's session too.
- `report_of`: a child's answer is a model's text. It stays fenced, and cannot close its own block.
