from src.app.config import load_config


def test_default_sample_rate() -> None:
    assert load_config({})["sample_rate"] == 48000
