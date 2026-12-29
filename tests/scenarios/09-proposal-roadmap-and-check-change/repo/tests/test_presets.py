from src.presets.store import load_preset


def test_load_preset():
    assert load_preset('{"name": "init"}')["name"] == "init"
