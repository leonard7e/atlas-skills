import json


def load_preset(raw: str) -> dict:
    data = json.loads(raw)
    if "name" not in data:
        raise ValueError("missing name")
    return data
