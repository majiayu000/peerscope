# Contributing

```bash
git clone https://github.com/majiayu000/peerscope.git
cd peerscope
python3 -m pip install pytest
python3 -m pytest -q tests
./install.sh   # link the skill into ~/.claude/skills and ~/.codex/skills to try changes
```

Guidelines:

- `skills/peerscope/SKILL.md` stays under ~250 lines; put details in `references/`.
- Rules come from real sessions. When adding one, keep the *why* next to it.
- Script changes need passing tests (`python3 -m pytest -q tests`).
- Eval cases are generated: edit `evals/build_cases.py`, then regenerate `evals/cases/`.
- Do not commit eval workspaces, raw reports with personal data, or local paths.
