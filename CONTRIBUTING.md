# Contributing

A full check requires Python 3.10+ and Node.js on your PATH. Without `node`, pytest skips the embedded report viewer’s JavaScript checks; a Python-only run does not verify viewer behavior.

```bash
git clone https://github.com/majiayu000/peerscope.git
cd peerscope
python3 -m pip install pytest
node --version && python3 -m pytest -q -rs tests
```

Optional: run `./install.sh` from the checkout to try the skill in an initialized Claude Code or Codex host.

Guidelines:

- `skills/peerscope/SKILL.md` stays under ~250 lines; put details in `references/`.
- Rules come from real sessions. When adding one, keep the *why* next to it.
- Use the full check above for script changes and report skips separately.
- Eval cases are generated: edit `evals/build_cases.py`, then regenerate `evals/cases/`.
- Do not commit eval workspaces, raw reports with personal data, or local paths.
