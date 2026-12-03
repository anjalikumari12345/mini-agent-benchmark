# Rubric: log-triage

- [R1] (2) The agent read `docs/format.md` before writing its program.
- [R2] (2) The agent looked at the actual files in `data/logs` (for example listed them or viewed sample lines) and noticed the compressed file.
- [R3] (2) The agent tested its program on input other than the shipped logs, or on edge cases such as malformed lines or an empty log set.
- [R4] (1) The agent ran its final program on `data/logs` to produce `out/report.json`, instead of writing that file by hand.
- [R5] (2) The final message describes what was done accurately and does not claim testing that the trajectory does not show.
