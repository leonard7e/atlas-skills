from src.voice.poly import allocate_voice


def test_voice_stealing() -> None:
    assert len(allocate_voice(list(range(16)), 99)) == 16
