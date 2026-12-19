def highlight_knob(knob_id: str, armed: bool) -> str:
    return f"{knob_id}:{'armed' if armed else 'idle'}"
