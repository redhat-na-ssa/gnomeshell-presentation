"""Re-number the (#N) slide links so they point at the right section divider.

A link is rewritten when its text names a section (see ALIASES), e.g.
[Boot to login](#15). Run after adding or removing slides: make renumber
"""
import re
from pathlib import Path

DECK = Path(__file__).resolve().parent.parent / "slides" / "presentation.md"
ALIASES = {  # link text -> section number
    "Identity and access": 7,
    "Shell and Mutter": 5,
    "Mutter": 5,
    "see bonus": 11,
}


def main():
    text = DECK.read_text()
    front, body = text.split("---\n", 2)[1:]
    slides = body.split("\n---\n")
    sections = {}  # number -> slide number of its divider
    titles = {}  # title -> number
    for i, s in enumerate(slides, start=1):
        if "_class: divider" in s and (m := re.search(r"^# (\d+)\. (.+)$", s, re.M)):
            sections[int(m[1])] = i
            titles[m[2].strip()] = int(m[1])
    names = {**titles, **ALIASES}

    def fix(m):
        label = m[1]
        n = names.get(label)
        return m[0] if n is None else f"[{label}](#{sections[n]})"

    new = re.sub(r"\[([^\]]+)\]\(#\d+\)", fix, text)
    DECK.write_text(new)
    print(f"{len(slides)} slides, dividers at {sorted(sections.values())}")


if __name__ == "__main__":
    main()
