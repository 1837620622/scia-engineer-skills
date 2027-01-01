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

## Dependency audit exemptions

- **pillow 13.0.0 — CVE-2026-137940 / GHSA-rr9w-vmjp-9cg9** (ImageMath integer division and modulo can
  trigger a hardware exception; NVD: affected before 13.1.0, CVSS 4.0 5.7; no fixed release on PyPI as of
  2027-01-01, latest is 13.0.0). pillow is not a direct dependency: it is pulled in only by the optional
  `matplotlib` preview extra in `requirements.txt`. No script in this repository imports `PIL` or uses
  `ImageMath`; previews are written by matplotlib's own PNG writer (Agg), so this path is not reachable
  by the scripts here. Interim handling until pillow 13.1.0 is on PyPI: the `pip-audit` step in CI
  adds `--ignore-vuln CVE-2026-137940` (one line in `.github/workflows/ci.yml`, owner-maintained);
  then upgrade pillow, remove the flag and this note. Reviewed 2027-01-01.
