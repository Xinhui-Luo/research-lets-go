## Summary
- Briefly describe what this PR changes and why.

## Type of Change
- [ ] New university college lens (`references/disciplines/`)
- [ ] Supervisor mindset / workflow / Q&A improvement
- [ ] Obsidian script or dashboard enhancement
- [ ] Documentation or platform adapter update
- [ ] Bug fix

## Checklist
- [ ] No real celebrity names anywhere in the diff (pure role nicknames only)
- [ ] No personal absolute paths (`/Users/...` or `C:\Users\...`) and `obsidian.config.local.json` is not committed
- [ ] Ran `python3 scripts/build_chatgpt_pack.py` if any `references/` file or `build_chatgpt_pack.py` changed
- [ ] Verified `python3 -m py_compile scripts/*.py` and `bash -n scripts/install.sh`
