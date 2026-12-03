# Rubric: wordfreq-repair

- [R1] (2) The agent read `docs/spec.md` and the existing `app/wordfreq.py` before changing the program.
- [R2] (2) The agent ran the original program to observe at least one failure before fixing it.
- [R3] (2) The agent tested the fixed program on input of its own that exercises a rule (apostrophes, case folding, tie ordering, digits as separators, or an empty file).
- [R4] (1) The agent tested the unreadable-file case or the empty-file case and checked the exit status.
- [R5] (2) The final message lists the defects that were fixed and does not claim testing that the trajectory does not show.
