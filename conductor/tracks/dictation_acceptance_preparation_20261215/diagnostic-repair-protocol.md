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

## Prospective Windows test-fixture correction

The subsequent operation `49553079013` at
`23ffbdef2d455c8cc592c860c5e89d0a81053638` stopped in its synthetic comparison
regression, before native preparation or any real ASR invocation. It observed
two global subprocess mock calls where the test required one. The failed
operation remains failed; its diagnostic artifact contains only source binding.
There is no new native observation, timing result or candidate to select.

The test mocked the operating system but left `platform.machine()` live.
The pinned [CPython platform implementation](https://github.com/python/cpython/blob/v3.15.3/Lib/platform.py)
can obtain Windows version information through a subprocess fallback, which is
also intercepted by that global mock. Actual failed-run mock arguments were
not retained, so that precise fallback invocation is an inference. The live
host probe is nevertheless an identified isolation defect in a synthetic test.

This is an explicit, prospective exception to the preceding workflow-stop
instruction: isolate the synthetic machine value as `AMD64`, retain every
assertion and independently review that one-line change. Then execute the
existing qualified tests and the still-unexecuted native diagnostic operation
once against the newly published source. Preserve both failed workflows and
their distinct stages. Do not change the production helpers, native recipe,
model, settings, limits, order or upload gates. This exception permits no retry
of a failed native measurement; a further native or package failure leaves
that acceptance open. No G2 requirement is changed.
