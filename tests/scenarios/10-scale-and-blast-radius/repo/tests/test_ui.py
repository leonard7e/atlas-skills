from src.ui.meter import decay_meter


def test_meter_decay() -> None:
    assert decay_meter(1.0) == 0.9
