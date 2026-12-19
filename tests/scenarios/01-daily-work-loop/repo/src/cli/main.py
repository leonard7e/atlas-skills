import sys

from src.core.gain import apply_gain


def main() -> None:
    sample, gain = float(sys.argv[1]), float(sys.argv[2])
    print(apply_gain(sample, gain))
