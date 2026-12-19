from src.core.gain import apply_gain


def test_linear_scaling() -> None:
    assert apply_gain(2.0, 0.5) == 1.0
    assert apply_gain(3.0, 0.0) == 0.0


def test_negative_gain_clamped() -> None:
    assert apply_gain(4.0, -0.5) == 0.0
    assert apply_gain(-2.0, -1.0) == 0.0
