# Bounded failure-diagnostic repair

Prospective note, 15 December 2026. The frozen CPU comparison protocol,
revision 2, and the replacement protocol remain unchanged. This note records
a failure in the replacement operation and permits one further source-bound
operation only after repairing and reviewing the missing diagnostics.

## Observed failure

[Run 49546006465](https://github.com/edithatogo/aegisworkbench/actions/runs/49546006465),
job `152547338865`, used application source
`1e92f09f34ffffe4f4d452d9c4ca5cb18240ee90`. Native preparation, repeated
standalone assembly and the relocated native/browser qualification passed.
The subsequent comparison failed at `conservative_transcription`: its child
returned exit 2. It did not reach the dispatch comparison, matching Workbench
qualification or success-only candidate upload.

The shared qualification wrapper captured but discarded the child's error
output; the comparison retained elapsed time only on success. Consequently,
the retained evidence does not establish the inner error or precise elapsed
time. The outer 600-second subprocess timeout did not fire. Neither an inner
300-second ASR timeout nor a transcription-content failure is established.
The earlier successful d7 pair and this incomplete replacement remain separate
records; neither may be relabelled as a successful current delivery.

## Repair and single subsequent operation

Repair the existing qualification helper and comparison receipt to preserve
content-free, bounded diagnostics on failure: the child exit code, measured
elapsed time and only recognised CLI error categories. Redact unknown output;
do not include raw stdout, stderr, paths, transcript or credentials.
Preserve nonzero exit rejection and every existing success assertion. Focused
tests must demonstrate recognised-error capture, unknown/private-output
redaction, elapsed-time retention and continued failure rejection.

After independent review and publication of the exact changed source, invoke
the existing candidate workflow once, bound to that full revision. Keep the
engine/model/fixture, source patch, order, two threads, inner 300-second ASR
limit, outer 600-second process limit, browser checks, package checks and
success-only upload unchanged. Do not add a bypass, change a threshold, rerun
the archived documentation diagnostic or pool/select timing results. This
operation obtains the previously missing failure evidence and completes the
existing checks if they pass; it does not retrospectively diagnose the failed
run.

Retain all attempts. If the further operation fails, stop candidate attempts
in this lane, report the now-observable failure and leave the affected package
acceptance open. Do not infer physical-device, microphone, clinical-accuracy
or owner acceptance from either outcome. G2 remains unchanged.
