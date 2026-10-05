# peerscope — repo rules

- The skill lives in `skills/peerscope/`; SKILL.md stays under ~250 lines, details go to `references/` (loaded on demand).
- Script changes: `python3 -m pytest -q tests` must pass.
- Lessons come from real past sessions; when adding a rule, keep the *why* next to it.
- Skill-level evals: `evals/evals.json` (skill-creator format); workspaces go to `../peerscope-workspace/`, never inside this repo.
