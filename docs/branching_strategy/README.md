# Branching strategy

- `main`: the stable, always-working branch. Updated only by merging `default` after the tests pass locally
  (`python manage.py test`).
- `default`: the shared working branch. Nandhini and Shithil commit here; use short feature branches
  (`feature/team-mode`, `fix/heatmap-after`) for anything that takes more than a day.
- Commit messages say what changed (`Add CSV export for the risk register`), not `fix` / `update` / `wip`.

## Workflow

1. `git pull origin default` before starting.
2. Commit small, push to `default` (or open a PR from your feature branch).
3. When the tests pass: `git checkout main && git pull && git merge default && git push`.
4. Never commit `.env`, API keys, `db.sqlite3` or model weights (see `.gitignore`).
