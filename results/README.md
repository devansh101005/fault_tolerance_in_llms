# results/

Raw outputs only, produced by scripts in this repo.

- File names: `YYYY-MM-DD_<tag>.csv` (sim) or `YYYY-MM-DD_<run_id>.csv` (lab).
- Every file must have a matching `RESULT` entry in `LOG.md` with the exact
  command, git hash, machine and versions.
- Never edit a results file by hand. If something is wrong, fix the script and
  re-run; keep the old file and log why it is superseded.
