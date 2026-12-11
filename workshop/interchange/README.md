# Interchange between subtasks

Shared scratch space where one subtask (an agent, a person, an analysis) leaves
results for the next one. Not part of the model; nothing in the workflow reads
from here.

Conventions:

- One subfolder per subtask: `YYYY-MM-DD_<short-topic>/` (e.g. `2026-12-11_wind-profile-fit/`).
- Each subfolder holds a `NOTES.md` that states: the question, what was done,
  the result in one or two sentences, and the files it produced.
- Keep files small (CSV, PNG, short scripts). No `.nc` networks or weather
  data; point to their path under `results/` or `resources/` instead.
- Nothing about the test week (15 to 21 September 2025) observed outcomes goes
  in here (see AGENTS.md).
