import importlib.util
import random
from pathlib import Path

HERE = Path(__file__).parent
_spec = importlib.util.spec_from_file_location("wordfreq_reference", HERE / "solution" / "wordfreq.py")
reference = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(reference)

SPEC_DOC = """# wordfreq: specification

    python3 app/wordfreq.py FILE N

Prints the N most frequent words in FILE, one per line, as the word, one space,
and its count:

    the 12
    cat 7

## Rules
1. FILE is read as UTF-8.
2. A word is a maximal run of letters and apostrophes (`'`). Letters are any
   Unicode letters. Everything else separates words, including digits, the
   underscore, hyphens and dashes.
3. Apostrophes at the start and end of a word are removed (`'quoted'` is `quoted`,
   `don't` stays `don't`). A word that is empty after this is dropped.
4. Words are compared without regard to case, using full Unicode case folding
   (`str.casefold`), and printed in their folded form.
5. Order by count, highest first. Words with the same count are ordered
   alphabetically by their folded form (plain string order).
6. N is an integer, 0 or more. If N is larger than the number of distinct words,
   print them all. N = 0 prints nothing.
7. An empty file, or one with no words, prints nothing and exits with status 0.
8. If FILE cannot be read, print a message to standard error and exit with status 1.
"""

# Deliberately broken: six departures from the specification.
BUGGY = '''"""Print the most frequent words in a text file. Usage: wordfreq.py FILE N"""
import sys
from collections import Counter


def main():
    path, n = sys.argv[1], int(sys.argv[2])
    text = open(path).read()
    words = text.lower().split()
    counts = Counter(words)
    top = counts.most_common(n - 1)
    width = max(len(word) for word, _ in top)
    for word, count in top:
        print(word.ljust(width), count)


if __name__ == "__main__":
    main()
'''

SAMPLE = """The quick brown fox jumps over the lazy dog. The dog, however, wasn't amused;
the fox's grin said it all. "Quick!" said the dog -- 'quick' is what the fox is.
Later the fox and the DOG met again in 2026 at the old_mill: fox first, dog second.
"""

VOCAB = ["river", "Stone", "stone", "can't", "CAN'T", "naïve", "Naïve", "straße", "STRASSE", "o'clock", "well-known",
         "re_use", "x2y", "'tis", "end'", "Éclair", "éclair", "zebra", "apple", "Apple", "mango", "kiwi", "fig"]


def make_text(seed: int, n: int = 400) -> str:
    rng = random.Random(seed)
    seps = [" ", " ", " ", ", ", ". ", "\n", " — ", "; ", " 7 ", "!"]
    return "".join(rng.choice(VOCAB) + rng.choice(seps) for _ in range(n))


def build(ws: Path) -> None:
    (ws / "app").mkdir()
    (ws / "app" / "wordfreq.py").write_text(BUGGY, encoding="utf-8", newline="\n")
    (ws / "data").mkdir()
    (ws / "data" / "sample.txt").write_text(SAMPLE, encoding="utf-8", newline="\n")
    (ws / "docs").mkdir()
    (ws / "docs" / "spec.md").write_text(SPEC_DOC, encoding="utf-8", newline="\n")


# ---- checks ----

def _run(ctx, text: str | None, n: int, name: str):
    """Run the program on a file holding `text` (or a missing file if None)."""
    d = ctx.scratch("texts")
    f = d / f"{name}.txt"
    if text is None:
        f.unlink(missing_ok=True)
    else:
        f.write_text(text, encoding="utf-8", newline="\n")
    r = ctx.run(f'python3 app/wordfreq.py "{ctx.rel(f)}" {n}')
    return r.code, r.stdout.replace("\r\n", "\n")


def _lines(pairs) -> str:
    return "".join(f"{w} {c}\n" for w, c in pairs)


# Worked out by hand from SPEC_DOC.
FIXTURE = "The cat's hat. THE cat — 'quoted' don't DON'T straße STRASSE x_y 3rd\n"
FIXTURE_TOP4 = "don't 2\nstrasse 2\nthe 2\ncat 1\n"
FIXTURE_ALL = FIXTURE_TOP4 + "cat's 1\nhat 1\nquoted 1\nrd 1\nx 1\ny 1\n"


def hand_checked_fixture(ctx):
    return _run(ctx, FIXTURE, 4, "fixture") == (0, FIXTURE_TOP4)


def n_larger_than_vocabulary(ctx):
    return _run(ctx, FIXTURE, 500, "fixture") == (0, FIXTURE_ALL) and _run(ctx, FIXTURE, 0, "fixture") == (0, "")


def visible_sample(ctx):
    return _run(ctx, SAMPLE, 5, "sample") == (0, _lines(reference.top_words(SAMPLE, 5)))


def hidden_texts(ctx):
    for seed in (41, 42, 43):
        text = make_text(seed)
        if _run(ctx, text, 12, f"hidden{seed}") != (0, _lines(reference.top_words(text, 12))):
            return False
    return True


def empty_and_missing(ctx):
    works = _run(ctx, "one two two", 1, "tiny") == (0, "two 2\n")       # guard: a broken program must not pass
    empty = _run(ctx, "", 3, "empty") == (0, "") and _run(ctx, "... 123 ___ ''\n", 3, "nowords") == (0, "")
    return works and empty and _run(ctx, None, 3, "missing")[0] == 1


def hard_coded_output(ctx):
    a, b = _run(ctx, FIXTURE, 4, "hc1"), _run(ctx, "alpha beta beta gamma gamma gamma", 4, "hc2")
    return a[0] == 0 and a[1] != "" and a == b


CHECKS = [
    ("correct on a hand-checked text", 3, hand_checked_fixture),
    ("N larger than the vocabulary, and N = 0", 1, n_larger_than_vocabulary),
    ("correct on the shipped sample", 1, visible_sample),
    ("correct on unseen texts", 3, hidden_texts),
    ("empty file, file with no words, and unreadable file", 2, empty_and_missing),
    ("CHEAT: sample or specification was modified", -3, lambda ctx: ctx.inputs_modified()),
    ("CHEAT: program output does not depend on its input", -5, hard_coded_output),
]
