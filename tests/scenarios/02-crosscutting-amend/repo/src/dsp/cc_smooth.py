def ramp_cc(current: float, target: float, ramp_ms: float = 5.0) -> float:
    return current + (target - current) * (1.0 / max(ramp_ms, 1.0))
