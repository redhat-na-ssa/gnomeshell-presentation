"""Verify that every (#N) link in the deck points to a divider slide."""
import re
import sys
from pathlib import Path

deck = Path(__file__).resolve().parent.parent / "slides" / "presentation.md"
text = deck.read_text()
# strip front matter, split on slide separators
body = text.split("---\n", 2)[2]
slides = re.split(r"\n---\n", body)
count = len(slides)
bad = 0
for m in re.finditer(r"\]\(#(\d+)\)", body):
    n = int(m.group(1))
    if not (1 <= n <= count) or "_class: divider" not in slides[n - 1]:
        print(f"link #{n} does not point to a divider")
        bad += 1
print(f"{count} slides checked, {bad} bad links")
sys.exit(1 if bad else 0)
