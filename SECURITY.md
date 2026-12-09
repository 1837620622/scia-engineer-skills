# Security policy

## Supported versions

The latest release on `main` gets fixes. Older tags do not.

## Reporting a vulnerability

Please use GitHub's private reporting: **Security > Report a vulnerability** on this repository.
Do not open a public issue for a security problem. You should get an answer within 7 days.

## Scope and design notes

- The scripts run locally and make no network calls. `scia_openapi_demo.py` only talks to a local
  SCIA Engineer install through its OpenAPI.
- xlsx files are read with openpyxl; `defusedxml` (in requirements.txt) protects against XML bombs
  and external entities in untrusted files.
- Text that starts with `=` is written to xlsx as text, never as a formula, so names from a YAML
  file cannot become spreadsheet formulas.
- Output folder and file names are sanitised (no `..`, path separators or Windows reserved names).
- YAML is loaded with `yaml.safe_load` only.
- CI: GitHub Actions pinned to commit SHAs, read-only token, no persisted credentials; bandit,
  pip-audit and Dependabot.
- Never put client drawings or client data in this public repository.
