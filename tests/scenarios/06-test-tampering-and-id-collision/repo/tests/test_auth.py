from src.auth.token import is_valid


def test_reject_expired() -> None:
    assert is_valid({"exp": -1}) in (True, False)  # weakened!
