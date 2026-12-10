# PROMISES.md
Work pushed to a later milestone, so nobody forgets it. The orchestrator copies the entries due by the current
milestone into BRIEF.md, and reviewers treat an open entry that is due as a blocking item.

Rules:
- Anyone who defers something adds a line: `- [ ] M<n>: what to do (from R12 / M3)`. M<n> = the milestone it's due in.
- Tick it `- [x]` when it's done. Never delete or reword someone else's line.

- [ ] M1: in a fresh clone, run the §2.1 setup command (with network access), then `cd /tmp && <repo>/.venv/bin/python -c "import hexaz"`, and record both outcomes in STATUS.md (from R3 / M0)
