# AI evaluation

Files here are written by `python manage.py evaluate_runs --label <name>` (add `--offline` to skip models).

- `eval_offline_baseline.*`: offline rule-based agents on the 5 fixed plans. Measured.
- Add `eval_<model>.*` once a hosted or local model has been run, then rate **quality (1-10)** by reading each run in the
  transcript, and note failures in `reviewer_notes`. Do not edit the measured columns by hand.
- For the "before / after improvement" in the final report, save two labelled runs (`--label before`, `--label after`) around the change.
