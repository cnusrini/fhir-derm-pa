# Repository development workflow

- Use only the existing `feature/emr-readme-context` branch for all development.
  Synchronize it with the latest `dev` before starting work; do not create additional
  feature branches unless the repository owner explicitly requests them.
- Keep implementation, tests, documentation and workflow changes on feature branches.
- Run the relevant checks before merging a feature branch into `dev`.
- Push feature branches and merge completed, verified work into `dev`.
- Release flow is `feature/*` → `dev` → `main`.
- The repository owner performs all merges into `main`. Agents must not commit,
  push or merge changes directly into `main`.
- Finish work on a feature branch so subsequent development continues there.

See `CONTRIBUTING.md` for setup and required quality checks.
