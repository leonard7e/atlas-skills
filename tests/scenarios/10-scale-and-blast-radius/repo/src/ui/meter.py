def decay_meter(peak: float, factor: float = 0.9) -> float:
    return max(0.0, peak * factor)
