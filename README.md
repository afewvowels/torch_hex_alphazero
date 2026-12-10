# torch_hex_alphazero

An AlphaZero-style Hex player: Python/PyTorch training code (`hexaz/`) and a static web page (`web/`).

## Setup

```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/pip install -e .
```

## Tests (referee)

Usage: `scripts/referee.sh M<n>`, where `M<n>` is the milestone name (for example `M0` or `M10c`).
The referee also requires that milestone's test file to exist. Example:

```
scripts/referee.sh M0
```
