# Git Wrapped

Git Wrapped is a local CLI that combines contribution activity from your
different Git providers into a single report and a shareable PNG.

GitHub interactions require the `gh` CLI to be installed and authenticated.

## Supported Providers

- GitHub
- GitHub Enterprise

## Usage

```shell
git-wrapped --github USERNAME --year 2025
```

Multiple profiles can be supplied via the same parameter; add the custom host if required (i.e.: for GHE hosts)

```shell
git-wrapped \
  --github octocat \
  --github octocat@github.example.com \
  --output-dir wrapped
```

By default the results will be rendered as CLI Output and a PNG.

## Adding a Provider

Use the [GitHub provider](src/git_wrapped/adapters/output/github_cli_provider.py)
as a reference. A provider only needs to:

- Implement
  [`ForFetchingGitStats`](src/git_wrapped/domain/ports/output.py).
- Return a valid `ProfileStatistics`, or `None` when data is unavailable.
- Add a distinct Click option for its profiles and register the provider in
  [`__main__.py`](src/git_wrapped/__main__.py), so it can be distinguished
  from the existing `--github` input.

Add a new `ProfileOrigin` when the provider requires its own identity.

