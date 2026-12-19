from src.dsp.osc import wrap_phase


def test_osc_wrap() -> None:
    assert 0.0 <= wrap_phase(1.5) < 1.0
