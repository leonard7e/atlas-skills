import tomllib


def parse_config(text: str) -> dict[str, object]:
    return tomllib.loads(text)
