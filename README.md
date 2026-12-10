# torch_hex_alphazero

An AlphaZero-style Hex player: Python/PyTorch training code (`hexaz/`) and a static web page (`web/`).

## Setup

```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/pip install -e .
```

## Tests (referee)

Run `scripts/referee.sh M<n>` with the milestone name. The referee requires a
milestone test file unless the milestone is tagged `tests: none` (`M10c`, `M12`,
`M15`, `M20b`, or `M22`). For M0, run

```
scripts/referee.sh M0
```
