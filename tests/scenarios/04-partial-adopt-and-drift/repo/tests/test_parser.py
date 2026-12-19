from src.parser.lexer import parse_config


def test_inline_table() -> None:
    assert parse_config("a = {x = 1, y = 2}") == {"a": {"x": 1, "y": 2}}
