"""Black-box tests: send a text to the search and look only at the answer.

Run: python3 test_bot.py   (needs internet)
"""

from search import search

NO_STATION = "There is no Swiss station called"
HOW_TO = "Please write it like this"

# (what the user types, what the answer must contain)
TESTS = [
    # Correct input
    ("Cham - Luzern", "Cham → Luzern"),
    ("Cham - Lugano", "Planned arrival"),
    ("cham alpenblick - zug", "Cham Alpenblick → Zug"),
    ("Zurich - Geneve", "Zürich HB → Genève"),
    ("Cham — Luzern", "Cham → Luzern"),
    # Wrong station names
    ("Cham - asdfgh", NO_STATION),
    ("qwertz - Zug", NO_STATION),
    ("Cham - Rotkreutz", "Did you mean: Rotkreuz"),
    ("Berlin - Zug", NO_STATION),
    ("Cham - Paris", NO_STATION),
    ("123 - !!!", NO_STATION),
    # Not a connection at all
    ("hello", HOW_TO),
    ("Cham", HOW_TO),
    ("Cham - ", HOW_TO),
    (" - ", HOW_TO),
    ("", HOW_TO),
    ("/abc", HOW_TO),
    ("x" * 4000, HOW_TO),
    ("Zug - Zug", "same station"),
]

failed = 0
for text, expected in TESTS:
    answer = search(text)
    if expected in answer:
        print("OK    ", repr(text[:40]))
    else:
        failed += 1
        print("FAILED", repr(text[:40]), "answered:", answer)

print(f"\n{len(TESTS) - failed} of {len(TESTS)} tests passed")
