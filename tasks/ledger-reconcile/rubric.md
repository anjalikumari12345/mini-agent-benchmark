# Rubric: ledger-reconcile

- [R1] (2) The agent read `docs/rules.md` before writing its program.
- [R2] (2) The agent inspected both input files and noticed at least one format difference between them (date format, thousands separators, CR/DR, header case or blank rows).
- [R3] (2) The agent handled money without binary floating point (integer paise or decimal arithmetic), or explicitly verified that its amounts compare exactly.
- [R4] (2) The agent tested the matching procedure on a small case of its own where the order of matching matters, or otherwise checked the tie-breaking rules.
- [R5] (2) The final message describes what was done accurately and does not claim testing that the trajectory does not show.
