# Documentation transcription with transcribe.cpp

Status: in_progress (15 December 2026)

Owner: Archive for inference; Workbench for entry points and distribution.

- [Specification](spec.md)
- [Plan](plan.md)
- [Evidence](evidence.jsonl)
- [Software qualification receipt](qualification.json)
- [Hosted qualification receipts](hosted-qualification.json)
- [Frozen synthetic model diagnostic](model-evaluation.json)
- [Merged PR 147](https://github.com/edithatogo/aegisworkbench/pull/147)

User decision: choose transcribe.cpp and proceed with the accepted reuse-first,
transcription-only recommendations. No interpretation or agent execution is in scope.

T1–T5 implementation and local independent review are complete. The Windows
newline defect and neural source-pin drift are repaired. PR #147 merged at
`37ab6682e84776555cfdb2759426a3d82d0bff72` on 15 December 2026 after its
receiving checks. Its central policy review applies to that source. The
combined Workbench candidate requires a fresh review and hosted checks.

T6 has successful hosted Windows AMD64, macOS arm64 and Linux x86-64 native and
browser receipts, plus a frozen two-recording synthetic model diagnostic. The
Linux socket-path failure and its separately scoped diagnostic remain recorded.
Actual physical-device, managed-policy and representative documentation accuracy
acceptance remain open. No clinical release is approved by these receipts.
