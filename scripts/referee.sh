#!/usr/bin/env bash
# Referee (SPEC §2.1): pytest (excluding slow tests), then node tests.
# Usage: scripts/referee.sh [M<n>]
# Last line is always `RESULT: PASS` or `RESULT: FAIL (<reason>)`; exit 0 or 1.
# The repo root is found from this script's own location, so a copy of this
# script inside another tree tests that tree, whatever the cwd.
set -u

# Milestones tagged `tests: none` in SPEC.md: no milestone test file required.
NO_TEST_MILESTONES="M10c M12 M15 M20b M22"

fail() {
    echo "RESULT: FAIL ($1)"
    exit 1
}

# CDPATH is unset so `cd` neither searches other dirs nor prints the path (R1).
# The `missing root` reason is a guard only (STATUS.md lists it as a new name).
unset CDPATH
# Ignore inherited runner settings that can change test selection or execution.
unset PYTEST_ADDOPTS PYTEST_PLUGINS NODE_OPTIONS NODE_TEST_CONTEXT
ROOT="$(cd -- "$(dirname -- "$0")/.." && pwd)" || fail "missing root"
cd -- "$ROOT" || fail "missing root"

MILESTONE="${1:-}"

# Interpreter rule: .venv/bin/python if it exists, else python3 (R8, R12).
# Existence, not executability: a broken venv must fail as `pytest`, never fall
# back silently. A dangling symlink (base interpreter upgraded away) counts too.
if [ -e "$ROOT/.venv/bin/python" ] || [ -L "$ROOT/.venv/bin/python" ]; then
    PY="$ROOT/.venv/bin/python"
else
    PY="python3"
fi

if [ -n "$MILESTONE" ]; then
    case " $NO_TEST_MILESTONES " in
        *" $MILESTONE "*) ;;
        *)
            if [ ! -f "tests/milestones/test_${MILESTONE}.py" ] && [ ! -f "web/test/${MILESTONE}.test.js" ]; then
                echo "referee: no tests/milestones/test_${MILESTONE}.py or web/test/${MILESTONE}.test.js"
                fail "missing test"
            fi
            ;;
    esac
fi

echo "referee: $PY -m pytest -q -m \"not slow\" tests/"
"$PY" -m pytest -q -m "not slow" tests/ || fail "pytest"

shopt -u failglob
shopt -s nullglob
JS_TESTS=(web/test/*.test.js)
shopt -u nullglob
if [ "${#JS_TESTS[@]}" -gt 0 ]; then
    echo "referee: node --test ${JS_TESTS[*]}"
    node --test "${JS_TESTS[@]}" || fail "node"
fi

echo "RESULT: PASS"
exit 0
