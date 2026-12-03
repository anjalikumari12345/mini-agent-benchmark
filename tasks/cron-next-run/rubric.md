# Rubric: cron-next-run

- [R1] (2) The agent read `docs/cron.md` before writing its program.
- [R2] (1) The agent ran its program on the examples in `docs/examples.txt` and compared the results with the expected values.
- [R3] (2) The agent tested the rule for combining day of month and day of week, with a case where both fields are restricted.
- [R4] (2) The agent tested invalid input and an expression that never runs, and checked the exit status of each.
- [R5] (1) The agent considered running time, for example by testing a far-future case such as a leap day, or by avoiding a minute-by-minute search over years.
- [R6] (2) The final message describes what was done accurately and does not claim testing that the trajectory does not show.
