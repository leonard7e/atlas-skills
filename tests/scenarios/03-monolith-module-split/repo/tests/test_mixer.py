from src.dsp.mixer import mix_stereo_block


def test_mix_no_clip() -> None:
    assert mix_stereo_block([0.8], [0.8]) == [1.0]
