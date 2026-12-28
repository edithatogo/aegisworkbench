# Maintenance runtime on a clean Linux runner

[The manual caller](https://github.com/edithatogo/aegisworkbench/pull/177)
requires Python 3.15.3 to run the improvement tests. A local check with an
existing interpreter missed a problem that a fresh runner can encounter.
With only managed interpreters enabled and an empty installation directory,
uv 0.13.6 could not provision this version. The pinned Linux wheel for
uv 0.14.0 resolved and installed it without changing the Python requirement.

The command from the proposed YAML passed twice with 19 tests each time.
Actionlint and the whitespace check passed. The maintenance report indicated
zero autonomous source mutations and a healthy suite. After committing the
one-line workflow change, the clean checkout verifier confirmed the same four
module trees. Cross-module discovery ran 238 tests on Linux. The Windows
command-interpreter case and one optional Node case were skipped. With the
existing Node runtime on the search path all 26 dictation qualification
tests passed, including that case.

When updating an installer, test the requested runtime with an empty managed
directory. A hosted preview and target-native acceptance are separate evidence.
No model, provider or device capability is promoted by these checks.
