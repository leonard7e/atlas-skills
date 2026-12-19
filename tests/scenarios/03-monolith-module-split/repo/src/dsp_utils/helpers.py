def clamp_db(value: float) -> float:
    return max(-96.0, min(12.0, value))
