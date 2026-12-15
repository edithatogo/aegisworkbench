# Dictation deployment-acceptance plan

## Status: BLOCKED — required G2 device/data evidence is not yet recorded

This is the owner-approved continuation of G2 from the
[engineering track](../../../modules/aegisarchive/conductor/tracks/dictation_transcribe_20261215/index.md).
The original criterion is unchanged. This plan coordinates acceptance of the
existing implementation and does not authorise another speech subsystem.

- [ ] T1 Record the deployment protocol and authorised inputs. *(AC1, AC2)*
  - **Files**: this track's specification, metadata and evidence; authorised
    external protocol and input inventory.
  - **Change**: Identify intended Windows/macOS managed devices and physical
    microphones, rights to representative licensed documentation recordings, independent
    reference/adjudication arrangements and owner-approved quality criteria.
    Freeze the source/package/model/settings and protocol before comparison.
  - **Verify**: Inspect the actual protocol, authorisations and inventory
    receipts. Record missing inputs as blocked; do not infer permission.
  - **Done when**: the deployment owner has approved a concrete protocol and the
    required device/data access is available.
  - **Do not**: put audio, transcripts or private device details in Git.
  - **Preparation completed, 15 December 2026**: the owner received a recording
    and review packet with fictional practice cards, blank evidence/adjudication
    worksheets, a proposed protocol and a hosted Windows standalone candidate.
    [Identities and limits](preparation.json) are recorded separately. Owner
    criteria, concrete intended devices and authorised representative inputs
    remain outstanding, so T1 is not complete.
- [ ] T2 Exercise the workflow on the actual managed devices and microphones. *(AC1)*
  - **Files**: this track's evidence; authorised external device receipts.
  - **Change**: Use the existing package and attended capture/import, review and
    export workflow on the target Windows/macOS devices. Record account/policy,
    source/model identity, physical capture, observed restrictions and cleanup.
  - **Verify**: Inspect actual target-machine receipts and the recorded workflow
    observations. Hosted/synthetic results remain supporting software evidence.
  - **Done when**: the required actual-device and physical-microphone behaviour
    has been observed and its limitations recorded.
  - **Do not**: bypass managed policy or replace a missing device with a CI claim.
- [ ] T3 Adjudicate representative documentation transcription. *(AC2)*
  - **Files**: this track's evidence; authorised external references, raw outputs
    and specialist adjudication records.
  - **Change**: Run the approved frozen comparison under its protocol.
    Preserve raw errors, correction effort and specialist decisions concerning
    words, numbers, units, negations, variants, accents and recording conditions.
  - **Verify**: Match the actual outputs and independent references to the
    protocol, then record the specialist's assessment against the agreed criteria.
  - **Done when**: the representative evidence and acceptance/refusal assessment
    are complete without replacing failures or changing criteria after results.
  - **Do not**: infer clinical accuracy from the earlier synthetic term scores or
    apply semantic corrections through the transcription pipeline.
- [ ] T4 Record the deployment owner's G2 decision. *(AC3)*
  - **Files**: this track's plan, metadata and evidence; Workbench registry and
    relevant consumer guidance.
  - **Change**: Review the actual T1–T3 evidence and record whether the unchanged
    G2 is satisfied, refused or remains open. Keep limitations and source identity.
  - **Verify**: Compare each G2 requirement with its actual receipt and decision;
    check that documentation and registry status agree.
  - **Done when**: the owner records the evidence-based disposition. A refusal
    or incomplete evidence leaves G2 open and does not become a pass.
  - **Do not**: infer a release approval or widen the non-agentic application scope.

If a tested package or policy changes, retain the old receipts and scope a new
comparison before executing it. Do not overwrite an ambiguous or failed attempt.
