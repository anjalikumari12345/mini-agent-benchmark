"""Print the most frequent words in a text file. Usage: wordfreq.py FILE N"""
import re
import sys
from collections import Counter

WORD = re.compile(r"(?:[^\W\d_]|')+")       # runs of letters and apostrophes


def top_words(text, n):
    words = (w.strip("'").casefold() for w in WORD.findall(text))
    counts = Counter(w for w in words if w)
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:n]


def main():
    path, n = sys.argv[1], int(sys.argv[2])
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        sys.exit(1)
    sys.stdout.reconfigure(encoding="utf-8")
    for word, count in top_words(text, n):
        print(word, count)


if __name__ == "__main__":
    main()
