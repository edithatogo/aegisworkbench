# Accessibility statement

Aegis Workbench aims to make its tools, documentation and contribution process usable by people with disabilities. We welcome [reports of barriers](#reporting-a-barrier), including problems with keyboard navigation, assistive technology or alternative input.

## Scope and conformance

Our target for web interfaces and documentation we maintain is [WCAG 2.2 Level AA](https://www.w3.org/TR/WCAG22/). Conformance is **not yet assessed**. We have yet to complete a comprehensive audit or assess specific combinations of browsers and assistive technology.

This statement covers the Workbench console, module interfaces, launchers, command-line tools and documentation. We do not control third-party sites, captured pages, external services, browsers or operating systems. Extracted text may lose the original reading order or omit information shown in images.

## Supported environments and limitations

The web console uses HTML, CSS and JavaScript in a modern browser. See the [README](README.md) for runtime requirements. The command line offers another way to complete some tasks. The [Archive action inventory](modules/aegisarchive/docs/CONSOLIDATION_CLI_PARITY.md) maps graphical controls to terminal commands and records their limits. The Workbench console does not execute reviewed commands.

Automated tests exercise selected keyboard actions, including opening graph details and returning focus. These checks cover individual interactions. We still need to test complete tasks using only the keyboard or a screen reader. We also need to check focus order and visibility, contrast, zoom, reflow, progress announcements and replay navigation.

## Reporting a barrier

If the problem involves a security vulnerability or sensitive leak, [report it privately](SECURITY.md). Do not post the details publicly.

For other barriers, sign in to GitHub, [open a new issue](https://github.com/edithatogo/aegisworkbench/issues/new/choose) and choose **Bug report**. Replace `[BUG]` in the title with `[ACCESSIBILITY]`. A short description of what you tried and where you got stuck is enough.

If helpful, include any of the following details.

- The tool or page, version and steps to reproduce the problem.
- What you expected, what happened and whether you could finish the task.
- Your operating system, browser, input method or assistive technology.
- An alternative interaction or format that would help.

Capture details are optional. You do not need to share logs, screenshots, a diagnosis or any medical information. Leave out private content, credentials, identifying details and private URLs.

Maintainers review reports alongside other defects on a best-effort basis. We cannot promise a response or fix by a particular date. See [support](SUPPORT.md) for other questions.

## Contributor expectations and assessment

Use semantic structure, clear control names, visible keyboard focus and meaningful text alternatives. Make progress and errors understandable without relying on colour, pointer input or sound alone. Provide a non-visual way to complete a task wherever practical.

For the next assessment, combine automated checks with manual tests. Use the keyboard and a screen reader, then check how each page reflows when enlarged. Use fictional examples to check the following tasks.

- Capture, search and replay content in Archive.
- Search Knowledge and navigate its graph.
- Record an observation in Motion and check the optional Study interface where supported.
- Review a Forge plan and check its terminal workflow.
- Configure the Workbench and use its launchers and command-line tools.

Record the revision, environment, results, known barriers and available keyboard or non-visual alternatives for each task. Fix reproducible problems and add regression checks. Review this statement when interfaces change or new evidence becomes available. See the [contribution guidelines](CONTRIBUTING.md).

Last reviewed on 15 December 2026.
