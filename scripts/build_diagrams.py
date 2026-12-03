"""Render diagrams from images/src/*.dot into images/generated/*.svg."""
from pathlib import Path

import graphviz

from build_locator import build as build_locators
from build_sequence import build as build_sequences

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "images" / "src"
OUT = ROOT / "images" / "generated"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for dot in sorted(SRC.glob("*.dot")):
        source = graphviz.Source(dot.read_text(), format="svg")
        source.render(filename=dot.stem, directory=str(OUT), cleanup=True)
        print(f"rendered {dot.name}")
    build_sequences(SRC, OUT)
    build_locators(OUT)


if __name__ == "__main__":
    main()
