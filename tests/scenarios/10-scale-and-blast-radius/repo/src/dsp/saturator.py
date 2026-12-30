import math


def saturate(sample: float) -> float:
    return math.tanh(sample)
