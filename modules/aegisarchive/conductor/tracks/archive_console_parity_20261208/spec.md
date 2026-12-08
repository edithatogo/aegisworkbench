# Archive console parity specification

## Requirements

- R1 Reuse the existing crawler, station, storage and WARC reader for terminal
  operations. Preserve the standalone Python CLI and existing command protocol.
- R2 Support profile selection and validation, including the profile wizard's
  editable target, scope and pacing fields, with the workbench-local interpreter.
- R3 Exercise native and browser capture routes, pause, resume, finalization,
  recovery, coverage, diagnostics and saved-record operations with fictional
  data. Preserve station authentication, pacing, recovery and archive ownership.
- R4 Provide a persistent terminal viewer for selecting, filtering, navigating
  and saving a selected archived record using the existing reader.

## Acceptance criteria

- AC1 Existing and new commands pass focused regression and negative cases on
  Python 3.15 and the repository's qualified Node runtime.
- AC2 The CLI guide and action map identify real commands and separate local
  fixture results from native-device and hosted acceptance.
- AC3 Archive baseline, profile and leak checks, station hardening and root
  cross-module synthetic acceptance pass on the committed module tree.
