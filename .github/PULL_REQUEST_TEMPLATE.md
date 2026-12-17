## Summary
- Briefly describe what this PR changes and why.

## Type of Change
- [ ] Domain / workflow guidance improvement (`references/`)
- [ ] Supervisor mindset / reading / Q&A improvement
- [ ] Obsidian script, PDF extractor, or dashboard enhancement (`scripts/`)
- [ ] Documentation or platform adapter update (`docs/`, `adapters/`)
- [ ] Bug fix

## Checklist
- [ ] No real celebrity names anywhere in the diff (pure role nicknames only)
- [ ] No personal absolute paths (`/Users/...` or `C:\Users\...`) and neither `obsidian.config.local.json` nor `radar.config.local.json` is committed
- [ ] Ran `python scripts/build_chatgpt_pack.py` if `SKILL.md`, any `references/` file, or `build_chatgpt_pack.py` changed
- [ ] Verified `python tests/run_regression.py`, `python -m unittest discover -s tests`, and `bash -n scripts/install.sh`
