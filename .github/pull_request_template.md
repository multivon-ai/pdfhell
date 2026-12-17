### What this PR does
<!-- What changed and why. Link the issue if there is one. -->

### How it was verified
<!-- The exact command and its result, for example `pytest tests/ -q`. -->

### Claims
<!-- Any number, comparison or capability claim needs a test or data file that proves it today. Name it here. -->

### Checklist
- [ ] New or changed traps build their answer key from code and set `forbidden_answers`
- [ ] Same seed still gives a byte-identical PDF (the generator tests cover this)
- [ ] `CHANGELOG.md` has a line under `[Unreleased]` if behaviour changed
