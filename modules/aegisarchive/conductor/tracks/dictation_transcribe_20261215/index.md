# Documentation transcription with transcribe.cpp

Status: completed — engineering archived in place; G2 open in the linked deployment track (15 December 2026)

Owner: Archive for inference; Workbench for entry points and distribution.

- [Specification](spec.md)
- [Plan](plan.md)
- [Evidence](evidence.jsonl)
- [Software qualification receipt](qualification.json)
- [Hosted qualification receipts](hosted-qualification.json)
- [Frozen synthetic model diagnostic](model-evaluation.json)
- [Frozen Actions evaluation plan](ci-evaluation-plan.json)
- [Actions implementation review](actions-review.md)
- [Initial Actions execution receipt](actions-qualification-initial.json)
- [Actions follow-up evidence](actions-qualification-followup.json)
- [Final engineering qualification](actions-qualification-final.json)
- [Deployment acceptance — G2 unchanged and open](../../../../../conductor/tracks/dictation_deployment_acceptance_20261215/index.md)
- [Merged PR 147](https://github.com/edithatogo/aegisworkbench/pull/147)
- [Received Actions PR 148 and linked archival follow-up](https://github.com/edithatogo/aegisworkbench/pull/148)

User decision: choose transcribe.cpp and proceed with the accepted reuse-first,
transcription-only recommendations. No interpretation or agent execution is in scope.

T1–T5 source integration completed in PR 147 at
`37ab6682e84776555cfdb2759426a3d82d0bff72`; the received tree matches the tested
head. Its final checks passed with the explicitly scoped skips retained.
The separately received Workbench integration in PR 149 supplies Python 3.15.3
and shared manifest snapshots. T6 retains those changes and requires fresh
qualification and a source-bound privacy review for the combined candidate.

T6 extends the existing GitHub Actions workflow under the owner's
15 December follow-up instruction. The frozen public diagnostic is complete.
The historical Python 3.15.2 standard-user correction passed; the integrated
3.15.3 source passed ordinary Windows/macOS/Linux qualification but exposed
a standard-user startup failure consistent with protected staging permissions.
The existing Workbench correction
is reused with its history and independently reviewed. The historical follow-up receipt
records the pending execution at its original source. The final receipt records
the subsequent `14ed7a47` standard-user pass on Python 3.15.3, all three ordinary
platform passes and exact-source receiving checks. Each result retains its
original source/runtime identity; failed attempts are preserved.
The owner-authorised engineering archive is complete in place: this directory
stays the authoritative record and the frozen evaluation paths are unchanged.
G2 remains unchanged and open in the linked Workbench deployment track for
physical-device, managed-policy, independent audio adjudication and
representative documentation-quality acceptance. PR 148 received the qualified
engineering tree at `00671bf7`. Its linked archival follow-up records the final
closure receiving checks separately from that earlier execution.
