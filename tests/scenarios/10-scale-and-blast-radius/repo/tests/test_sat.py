from src.dsp.saturator import saturate


def test_saturator_headroom() -> None:
    assert abs(saturate(4.0)) <= 1.0
