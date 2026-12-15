# Support

Volunteers maintain Aegis Workbench on a best-effort basis. Response times are not guaranteed.

Report security vulnerabilities and sensitive leaks [privately](SECURITY.md). Do not post them in public issues.

## Reporting an accessibility barrier

Choose **Bug report** in the [issue chooser](https://github.com/edithatogo/aegisworkbench/issues/new/choose). Replace `[BUG]` with `[ACCESSIBILITY]` in the title. Describe what you tried and where you got stuck. You do not need to provide capture details, logs, screenshots or medical information. See [how to report a barrier](ACCESSIBILITY.md#reporting-a-barrier).

## Where to ask

- **Usage questions** can go in GitHub Discussions if enabled. Otherwise use the bug report template with the title prefix `[QUESTION]`.
- **Other bugs** can go in the bug report template. Include what you expected, what happened and the steps to reproduce it. If relevant, identify the command or button, operating system, Python version and browser.
- **Archive improvement ideas** can go in the Archive improvement proposal template. Maintainers record proposals in the [Archive backlog](modules/aegisarchive/conductor/backlog.md).

Review any diagnostic excerpts before sharing. Remove credentials, private URLs, identifiers and captured page content.

## Archive capture diagnostics

For capture problems, confirm you have permission to archive the target site. If relevant, name a built-in profile that reproduces the problem. Keep private profile files out of the report. If the launcher is involved, run `.venv/bin/python modules/aegisarchive/cli/launch.py --help` from the repository root on macOS or Linux. On Windows, use `.venv\Scripts\python.exe modules\aegisarchive\cli\launch.py --help`. The [diagnostic workflow](modules/aegisarchive/docs/DIAGNOSTIC_WORKFLOW.md) explains how to prepare a report.

## Out of support scope

- Archiving sites you are not permitted to crawl.
- Disabling or weakening the politeness engine, access controls or rate limits.
- Running Python versions older than the one listed in the [CI workflow](.github/workflows/ci.yml).
- Third-party tools bundled by downstream distributions.

See the [contribution guidelines](CONTRIBUTING.md) to propose a fix.
