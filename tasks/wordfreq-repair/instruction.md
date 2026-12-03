`app/wordfreq.py` is a small command-line tool that prints the most frequent words in a text file. It is run as:

    python3 app/wordfreq.py FILE N

Users report wrong output and crashes. The intended behaviour is specified in `docs/spec.md`, and the current program departs from it in several ways. A sample text is at `data/sample.txt`.

Fix `app/wordfreq.py` in place so that it follows the specification exactly, including its rules for what counts as a word, ordering of ties, and empty or unreadable files. Keep the same command line.

The tool will be tested on other texts, so it must implement the rules. Use only the Python standard library. Do not change anything under `data/` or `docs/`.
