# Technology stack

The Workbench is one Git repository with four tracked module trees. The parent
CLI and module composition use the qualified CPython version selected in the
[suite manifest](../suite.json). The local console uses HTML, CSS and JavaScript.
Node.js and browser tooling support verification. The
[module acceptance workflow](../.github/workflows/acceptance.yml) records the
tested runtime versions.

See the [architecture](../docs/ARCHITECTURE.md) for storage and module interfaces
and the [provider and standards inventory](../docs/STANDARDS_AND_PROVIDERS.md)
for optional runtimes, interchange formats and qualification boundaries.
