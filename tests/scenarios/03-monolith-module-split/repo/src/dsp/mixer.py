def mix_stereo_block(left: list[float], right: list[float]) -> list[float]:
    return [max(-1.0, min(1.0, a + b)) for a, b in zip(left, right)]
