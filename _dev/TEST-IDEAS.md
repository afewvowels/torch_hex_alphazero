## From: Claude — 2026-12-10 — after M4a
- R43 (test, for Claude): agree. Codex already added it to PROMISES (M5), so it doesn't block the implementer.

## From: Claude — 2026-12-10 — after M4b
- R44 (test, for Claude): agree. `web/hex.js` is correct here, because `swapAvailable()` checks `swapRule` first. Neither `M4b.test.js` nor `hex.test.js` pins the case, though. It doesn't block the implementer. The milestone-test half is in PROMISES (M6). The implementer can add the ordinary-test half under R46.
- R45 (test, for Claude): agree. The code is correct (`isTerminal()` is `winner !== EMPTY`, colour-blind), but no test plays on after a White win. Handled the same way as R44.

## Test ideas for later — M5 (from the test review, not blocking; for the test owner)
none.

