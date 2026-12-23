# Web Info Extractor

This Python CLI extracts the title and unique links from one web page.

## Project structure

- `src/web_info_extractor/__init__.py` contains `WebInfoExtractor`,
  `is_http_url()`, `parse_html()`, and the CLI function `main()`.
- `pyproject.toml` declares dependencies, Ruff settings, and the CLI entry
  point `web-info-extractor = "web_info_extractor:main"`.
- `.python-version` selects Python 3.13. The project requires Python 3.13 or later.
- `uv.lock` records resolved dependency versions.
- `tests/test_web_info_extractor.py` covers parsing, requests, and CLI behavior.
- `.pre-commit-config.yaml` defines the local Ruff hooks.
- `README.md` documents installation, usage, and development commands.

## Functional requirements

- Accept one absolute HTTP or HTTPS URL on the command line.
- Have `main()` call `WebInfoExtractor(url).extract()`. The class retrieves
  HTML in `fetch_html()` using `requests`, a 10-second timeout, and HTTP
  status checking. Pass the HTML and final URL to `parse_html()`.
- Keep `parse_html(html, base_url)` separate and network-free. Use
  BeautifulSoup to extract the title and links. Both `parse_html()` and
  `extract()` return an empty string for a missing or blank title.
- Resolve relative links against the final response URL after redirects.
  Skip empty and unsupported links. Keep unique HTTP and HTTPS URLs in
  order of first appearance.
- Print `Title: ...` and `Links: N`, followed by one `- <absolute URL>` per
  line. Add the prefix only in the CLI. Leave an empty title blank.
- Handle invalid URLs and network or HTTP errors gracefully. Write errors
  to stderr and exit with code 1. Use code 2 for incorrect CLI usage and
  code 0 for success.

## Development rules

- Explain important changes before modifying files.
- Keep source code in `src/web_info_extractor/` and tests in `tests/`.
- Keep the core implementation below 150 lines.
- Write concise, readable Python with descriptive function and variable names.
- Separate network requests from HTML parsing.
- Avoid unnecessary dependencies and complex implementations.

## Setup and execution

Run commands from the repository root. Use uv to manage all dependencies.
Run `uv sync --locked` after cloning and whenever the lockfile changes.
Install the Git hook once per clone.

```sh
uv sync --locked
uv run pre-commit install
uv run web-info-extractor --help
uv run web-info-extractor "https://example.com"
```

Use `uv add` for runtime dependencies and `uv add --dev` for development
tools. Let uv update `uv.lock`. Review dependency changes in `pyproject.toml`
and `uv.lock` together and keep the lockfile under version control.

## Offline tests and coverage

Use `uv run pytest` for a quick test run. Tests must work offline. Use local
HTML fixtures and mock HTTP requests with `monkeypatch` or `unittest.mock`,
including redirects, HTTP errors, timeouts, and connection failures. Never
depend on live websites.

Run the full suite with coverage before committing.

```sh
uv run pytest --cov=web_info_extractor --cov-branch --cov-report=term-missing --cov-report=json:.venv/coverage.json
```

Require **100% statement coverage** and **at least 50% branch coverage**.
The terminal `Cover` column combines both metrics. Check
`percent_statements_covered` and `percent_branches_covered` under `totals`
in `.venv/coverage.json` separately. Do not exclude executable code to meet
these thresholds.

## Ruff and pre-commit

Keep `E4`, `E7`, `E9`, and `F` explicit in Ruff's lint selection. Retain the
additional `E`, `I`, `B`, and `UP` checks.

Run the lint and formatting checks, validate the hook configuration, and
verify both hooks against all tracked files.

```sh
uv run ruff check .
uv run ruff format --check .
uv run pre-commit validate-config
uv run pre-commit run --all-files
```

Use `uv run ruff check --fix .` for safe lint fixes and `uv run ruff format .`
to apply formatting. Review the diff after applying fixes. The installed
Git hook checks staged Python files without rewriting them. It runs only
Ruff, so run pytest with coverage separately.

## Before committing

1. Run all quality checks above and confirm that the tests pass, both
   coverage thresholds are met, and Ruff and pre-commit pass. After any
   fixes, rerun the checks on the final changes.
2. Review `git status --short`, `git diff`, and `git diff --cached`. Inspect
   new files too. Keep virtual environments, caches, and coverage artifacts
   out of commits, including `.venv/`, `__pycache__/`, `.pytest_cache/`,
   `.ruff_cache/`, `.coverage*`, `coverage.json`, and `htmlcov/`.
3. Summarize the changes and check results for the user. Request explicit
   user approval before committing. Never create a Git commit without it.
