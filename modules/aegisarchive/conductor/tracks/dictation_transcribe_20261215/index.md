# Documentation transcription with transcribe.cpp

Status: in_progress (15 December 2026)

Owner: Archive for inference; Workbench for entry points and distribution.

- [Specification](spec.md)
- [Plan](plan.md)
- [Evidence](evidence.jsonl)
- [Software qualification receipt](qualification.json)
- [Hosted qualification receipts](hosted-qualification.json)
- [Frozen synthetic model diagnostic](model-evaluation.json)
- [Reviewable PR 147](https://github.com/edithatogo/aegisworkbench/pull/147)

User decision: choose transcribe.cpp and proceed with the accepted reuse-first,
transcription-only recommendations. No interpretation or agent execution is in scope.

T1–T5 implementation and local independent review are complete. The Windows
newline defect and neural source-pin drift are repaired. The final consumer tree
is frozen for its central privacy review and normalized caller-only pin update;
the paired review and final protected receiving status are linked from PR 147.
Those checks remain required before integration.

T6 has successful hosted Windows AMD64, macOS arm64 and Linux x86-64 native and
browser receipts, plus a frozen two-recording synthetic model diagnostic. The
Linux socket-path failure and its separately scoped diagnostic remain recorded.
Actual physical-device, managed-policy and representative documentation accuracy
acceptance remain open. No clinical release is approved by these receipts.
