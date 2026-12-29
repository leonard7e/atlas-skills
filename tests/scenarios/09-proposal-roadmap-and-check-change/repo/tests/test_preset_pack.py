from src.presets.store import load_preset


def test_preset_pack():
    for i in range(16):
        assert load_preset(f'{{"name": "p{i}"}}')["name"] == f"p{i}"
