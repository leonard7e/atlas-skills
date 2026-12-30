MAX_VOICES = 16


def allocate_voice(active: list[int], note: int) -> list[int]:
    updated = [*active, note]
    return updated[-MAX_VOICES:]
