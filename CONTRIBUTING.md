# Contributing to lore

Where to start reading, and the few rules every change to lore follows.

## What to read

- [docs/contributing.md](docs/contributing.md): development setup, quality
  gates, workflow, and recipes.
- [AGENTS.md](AGENTS.md): code conventions and style rules.
- [docs/architecture.md](docs/architecture.md): module structure and
  pipeline stages.

## Before you open a pull request

Run every quality gate and make sure it passes:

```bash
make check
```

Write commit messages as
[Conventional Commits](https://www.conventionalcommits.org/):
`<type>: <subject>`, where the type is one of `feat`, `fix`, `refactor`,
`docs`, `test`, or `chore`. Use the imperative present tense, no capital
first letter, and no trailing period.

## Security issues

Do not report vulnerabilities in public issues. See
[SECURITY.md](SECURITY.md).
