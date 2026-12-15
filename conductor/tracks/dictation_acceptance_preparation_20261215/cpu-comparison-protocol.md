# Windows CPU comparison protocol

Revision 2, frozen before the first timed-pair execution on 15 December 2026.
The first candidate operation (`49532471033`) failed its prerequisite native
transcription and never entered the pair. This revision discloses the necessary
dispatch-only CLI startup patch; it changes no fixture, model, timing order,
settings or thresholds. The original protocol and failed operation are retained.
This is one ordered software comparison, not representative dictation evaluation
or a G2 acceptance score.

## Inputs and order

Use the source commit bound by the candidate workflow, pinned transcribe.cpp
`fcdf11ce393741db1bf7a84c9d3b6d74c6684866`, the existing locked turbo Q8 model
(`257aa7ec9121c22c167d5e2c49e3e76b4ba0e6e27ebc13074eba0a80f8190220`), and the
existing 11-second public JFK WAV
(`59dfb9a4acb36fe2a2affc14bacbee2920ff435cb13cc314a08c13f66ba7860e`).
The script accepts only that public fixture. No clinical data is involved.

1. Prepare the optional Windows CPU-dispatch build using upstream's maintained
   variant-selection mechanism, retaining the x64 fallback. Its hash-bound CLI
   startup patch calls the documented backend initialization API before model
   use and checks the result. Bind the exact original, patched and patch bytes
   through `provenance.source_patches`. Complete its separate native/browser
   qualification before preparing the comparison baseline.
2. Prepare a fresh conservative build from the same pinned upstream source,
   without the dispatch-only patch, using the current pinned flags and reusing
   the verified model bytes as a preparation cache.
3. Verify exact native inventories and every EXE/DLL's declared import names.
4. Invoke the same packaged Dictate Python entrypoint, first with the conservative
   manifest, then the dispatch manifest, each once. Both use English, automatic
   timestamps, two inference threads and the existing 300-second ASR timeout.

The candidate has already executed during native and browser qualification;
this can warm operating-system caches. There is no dedicated warm-up, cache
control or repetition in the timed pair. Both timed executions occur on the
same hosted machine. The order and preceding candidate execution prevent a
cold-start or controlled-cache interpretation. Preserve the historical
266.729-second native CLI result; it is not a fresh paired baseline.

## Observations and disposition

The recipes share the upstream pin and model; their prepared native source is
not identical. This measures the two disclosed build recipes, not an isolated
instruction-set effect.

Record full CLI elapsed time, source/package/manifest/native/model identities,
each recipe's source-patch declarations,
fixture identity, raw text digest, timestamp validity, actual settings and
failure stage. The time includes application startup, inventory verification,
model loading and inference. It is not a pure model-compute metric. Verify both
inventories afterward and retain failed receipts without relabelling a retry.

The existing source-bound transcription contract must pass. There is no new
speed or accuracy threshold and no post-hoc change to the archived diagnostic.
Report any text difference; one matching public sentence does not establish
clinical equivalence. A candidate may be supplied for evaluation only after
its separate native/browser/package checks pass. Actual workstation latency,
physical microphones, representative recordings and owner criteria stay in G2.
