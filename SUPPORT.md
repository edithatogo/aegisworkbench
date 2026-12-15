# Support

Volunteers maintain Aegis Workbench on a best-effort basis. Response times are not guaranteed.

Report security vulnerabilities and sensitive leaks [privately](SECURITY.md). Do not post them in public issues.

## Reporting an accessibility barrier

Choose **Bug report** in the [issue chooser](https://github.com/edithatogo/aegisworkbench/issues/new/choose). Replace `[BUG]` with `[ACCESSIBILITY]` in the title. Describe what you tried and where you got stuck. You do not need to provide capture details, logs, screenshots or medical information. See [how to report a barrier](ACCESSIBILITY.md#reporting-a-barrier).

## First run and command help

Follow the [installation guide](README.md#install). From the repository root, use a local environment with Python 3.15.3 or a qualified later 3.15 patch. The examples use macOS or Linux paths. On Windows, replace `.venv/bin/python` with `.venv\Scripts\python.exe`. Keep writable data outside the checkout.

```sh
.venv/bin/python --version
.venv/bin/python -I -B workbench.py verify
.venv/bin/python -I -B workbench.py --data-root ../aegis-support-data doctor
.venv/bin/python -I -B workbench.py --help
.venv/bin/python -I -B workbench.py serve --help
.venv/bin/python -I -B workbench.py console --help
```

Check that `verify` reports `"ok": true` before continuing. If it reports `checkout_changes`, inspect local edits and untracked files; preserve unpublished work.

For a first run with fictional data, use the [calendar import and console example](README.md#usage). It needs no live account connection. Keep the printed loopback URL private and stop the server with Ctrl-C.

Use the parent launcher to get help for each module.

```sh
.venv/bin/python -I -B workbench.py --data-root ../aegis-support-data run archive -- --help
.venv/bin/python -I -B workbench.py --data-root ../aegis-support-data run knowledge -- --help
.venv/bin/python -I -B workbench.py --data-root ../aegis-support-data run motion -- --help
.venv/bin/python -I -B workbench.py --data-root ../aegis-support-data run forge -- --help
```

See the [operating guide](docs/WORKBENCH_GUIDE.md), [terminal console actions](docs/R8_ACCEPTANCE.md#run-console-actions-from-the-terminal) and [Archive CLI guide](modules/aegisarchive/docs/CLI.md) for task-specific commands and capability limits.

## Where to ask

- **Usage questions** can go in GitHub Discussions if enabled. Otherwise use the [bug report template](.github/ISSUE_TEMPLATE/bug_report.md) with the title prefix `[QUESTION]`.
- **Other bugs** can go in the [bug report template](.github/ISSUE_TEMPLATE/bug_report.md). Include what you expected, what happened and the steps to reproduce it. If relevant, identify the command or button, operating system, Python version and browser.
- **Archive improvement ideas** can go in the [Archive improvement proposal template](.github/ISSUE_TEMPLATE/improvement_proposal.yml). Maintainers record proposals in the [Archive backlog](modules/aegisarchive/conductor/backlog.md).

Review any diagnostic excerpts before sharing. Remove credentials, private URLs (including the console URL), identifiers and captured page content.

## Archive capture diagnostics

For capture problems, confirm you have permission to archive the target site. Include the checkout revision and say whether the fictional example works. If relevant, name a built-in profile that reproduces the problem. Keep private profile files out of the report. If the launcher is involved, run `.venv/bin/python modules/aegisarchive/cli/launch.py --help` from the repository root on macOS or Linux. On Windows, use `.venv\Scripts\python.exe modules\aegisarchive\cli\launch.py --help`. The [diagnostic workflow](modules/aegisarchive/docs/DIAGNOSTIC_WORKFLOW.md) explains how to prepare a report.

## Out of support scope

- Archiving sites you are not permitted to crawl.
- Disabling or weakening the politeness engine, access controls or rate limits.
- Running outside the Python range in [suite.json](suite.json).
- Third-party tools bundled by downstream distributions.

See the [contribution guidelines](CONTRIBUTING.md) to propose a fix.
