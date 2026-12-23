# Web Info Extractor

Print the title and unique HTTP and HTTPS links from a single web page.
The tool reads the returned HTML without executing JavaScript or visiting the links.

## Installation

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and run
the following command from the repository root. The project requires Python
3.13 or later. uv can download a compatible interpreter if needed.

```sh
uv sync
```

## Usage

Pass an absolute HTTP or HTTPS URL. Quote URLs that contain shell characters
such as `&`.

```sh
uv run web-info-extractor "https://example.com"
uv run web-info-extractor --help
```

Example output for a page with two unique links

```text
Title: Project home
Links: 2
https://example.com/guide
https://example.com/about
```

The extractor resolves relative links against the final URL after redirects.
It prints each distinct absolute URL once, in order of first appearance.
Empty links and non-HTTP(S) schemes such as `mailto:` are skipped.

A missing or blank title appears as `Title: No title`. A page with no
matching links prints `Links: 0` and exits successfully.

Requests use a 10-second timeout. An invalid URL, HTTP error, or network
failure prints an error to standard error and exits with code 1. Incorrect
command-line usage exits with code 2.

## Development

Run these commands once per clone to install the locked development tools
and enable the Git hook. Run `uv sync --locked` again after the lockfile changes.

```sh
uv sync --locked
uv run pre-commit install
```

The hook checks staged Python files with the project's Ruff installation.
It leaves files unchanged. Run both hooks across all tracked files with
`uv run pre-commit run --all-files`.

### Lint and formatting

Run the checks individually from the repository root.

```sh
uv run ruff check .
uv run ruff format --check .
```

To apply safe lint fixes and format the code, run the following commands
and review the diff before staging changes.

```sh
uv run ruff check --fix .
uv run ruff format .
git diff
```

### Tests and coverage

The tests mock HTTP requests and do not need live websites.

```sh
uv run pytest
uv run pytest --cov=web_info_extractor --cov-branch --cov-report=term-missing
```

Keep statement coverage at 100% and branch coverage at or above 50%.
The terminal report combines both metrics in the `Cover` column. Add
`--cov-report=json:.venv/coverage.json` to see the separate percentages
under `totals`.
