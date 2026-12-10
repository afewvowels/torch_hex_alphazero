"""M0 config validation regression coverage."""

from hexaz.config import validate_config


def test_float_key_rejects_integer_too_large_to_convert():
    try:
        validate_config({"run": "smoke", "lr": 10**400})
    except ValueError as exc:
        assert "lr" in str(exc)
    else:
        raise AssertionError("lr must be representable as a finite float")
