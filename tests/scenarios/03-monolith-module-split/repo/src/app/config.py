def load_config(raw: dict[str, object]) -> dict[str, object]:
    return {"sample_rate": raw.get("sample_rate", 48000)}
