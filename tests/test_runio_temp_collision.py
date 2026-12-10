from unittest.mock import patch

from hexaz import runio


def test_atomic_write_preserves_temp_file_on_collision(tmp_path):
    target = tmp_path / "latest.json"
    existing_temp = tmp_path / ".tmp_latest.json.0123456789abcdef0123456789abcdef"
    existing_temp.write_bytes(b"another writer's data")

    with patch.object(runio, "_tmp_path", return_value=existing_temp):
        try:
            runio.atomic_write_bytes(target, b"new data")
        except FileExistsError:
            pass
        else:
            raise AssertionError("exclusive creation should fail on collision")

    assert existing_temp.read_bytes() == b"another writer's data"
    assert not target.exists()
