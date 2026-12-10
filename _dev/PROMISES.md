# PROMISES.md
Work pushed to a later milestone, so nobody forgets it. The orchestrator copies the entries due by the current
milestone into BRIEF.md, and reviewers treat an open entry that is due as a blocking item.

Rules:
- Anyone who defers something adds a line: `- [ ] M<n>: what to do (from R12 / M3)`. M<n> = the milestone it's due in.
- Tick it `- [x]` when it's done. Never delete or reword someone else's line.

- [x] M1: in a fresh clone, run the §2.1 setup command (with network access), then `cd /tmp && <repo>/.venv/bin/python -c "import hexaz"`, and record both outcomes in STATUS.md (from R3 / M0)
- [x] M1: add the deferred M0 runio/referee tests: python3-fallback test via a recording `python3` wrapper on PATH (no skip), fsync-failure injection for `atomic_write_bytes`/`publish_no_replace`, and an `os.link` boundary test (full tmp payload before link, link failure leaves no target/tmp) (from R4, R5, R10 / M0)
