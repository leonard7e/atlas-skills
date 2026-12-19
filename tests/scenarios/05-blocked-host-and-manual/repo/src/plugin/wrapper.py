from src.dsp.filter import biquad_step


def process_sample(x: float) -> float:
    return biquad_step(x)
