# Contributing to Porto SDK

This repository is the Python Porto SDK (`gruncellka-porto-sdk`).

The same product ships as [TypeScript](https://github.com/gruncellka/porto-sdk-typescript). Catalog facts live in [porto-data](https://github.com/gruncellka/porto-data). Behavioral contracts live in [porto-features](https://github.com/gruncellka/porto-features).

## Setup

Requires **Python 3.13**.

```bash
make
```

Creates `.venv`, installs the package editable with registry (PyPI) dependencies, and installs git pre-commit hooks (`make install-hooks`).

Hooks run the same leaf jobs as `make check` on every commit (registry, bindings, lint/format, types, test). BDD (`sdk` / `adapters`) and `build` stay in CI / `make validate`.

Subject prefer ≤50 characters, hard max 72. Optional body after a blank line, wrap at 72. `.githooks/commit-msg` rejects a subject or body line over 72, a body that does not follow a blank line, and a trailing period. Re-run `make install-hooks` once so an existing clone picks up that hook.

## Commands

Before a pull request:

```bash
make validate
```

`make help` lists targets.

| Command | What it runs |
| --- | --- |
| `make` / `make sync` | `.venv` + editable install + git hooks |
| `make install-hooks` | install/reinstall git pre-commit hooks |
| `make registry` | committed manifests use registry semver only |
| `make bindings` | PortoErrorCode matches porto-features |
| `make sync-bindings` | regenerate PortoErrorCode |
| `make lint` / `make types` / `make test` | ruff / mypy / unit tests |
| `make check` | registry + bindings + lint + types + test (also pre-commit) |
| `make sdk` / `make adapters` | SDK / adapters BDD |
| `make validate` | check + sdk + adapters |
| `make build` / `make artifact` | wheel + ArtifactContract + clean-env smoke |
| `make heavy` | Internetmarke canary + matrix (`I_ACCEPT_PAID_API_COST=1` + secrets) |

## Catalog and contracts

Committed manifests use PyPI ranges only. Local overlays (if any) are applied from outside this repository — this SDK does not detect or wire sibling checkouts.

Error codes are authored in porto-features (`errors.json`). Do not hand-edit `porto_sdk/errors/codes.py`. Status codes are authored in `statuses.json`. Do not hand-edit `porto_sdk/statuses.py`. After catalog changes: `make sync-bindings`, then commit. `make check` runs `make bindings`. Missing `statuses.json` in a published features package skips the status binding check.

## Pull requests

- Open the pull request into `dev`. When `dev` is green, fast-forward `main` to that SHA.
- Keep the change focused. Add tests when behavior changes.
- Run `make validate`.
- Update [CHANGELOG.md](CHANGELOG.md) for user-visible changes.
- Note **TypeScript parity** when changing resolve, mark, adapters, or scenarios.

## Releases

Version in `pyproject.toml` must match git tag `vX.Y.Z`. Bump with `bump2version` (`.bumpversion.cfg`; `tag = False` — create `vX.Y.Z` on `main` after `main` matches `dev`). PRs require the `validate` check. Tag publish runs validate → artifact → heavy → PyPI → GitHub Release.
