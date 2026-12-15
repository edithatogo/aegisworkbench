# Rust4PM dependency and interchange repair proposal

## Evidence and current boundary

Motion's bridge remains blocked from promotion by the audited advisories in its
committed provider lock. The exact failed audit and native fictional checks are
in [verification](verification.md). Do not ignore an advisory or promote the
scratch build because one subset has a clean audit.

An isolated provider candidate is retained at
`/Users/doughnut/.codex/worktrees/rust4pm-deps-20261209/rust4pm`, branch
`codex/rust4pm-deps-20261209`, commit
`4dd1d73ccee9aaf287b2d56cb1f3c5b9c42a19ca`. It is an unpromoted experiment
based on `85179f2aa80ba0be2bc0855c6c21d771c58264c9`, not a verified provider
release. Its patch is also retained privately with SHA-256
`a9b056281e88464a94755996605134e09b1a6ed359f3167b4abeda07144137ba`.

The current latest quick-xml 0.42 trial failed to compile with 99 provider API
errors. A second trial with patched quick-xml 0.41, rusqlite 0.43 and one mutable
SQLite connection compiled. A scratch Motion bridge built against that source
reported zero vulnerabilities in its narrower lock, with a chrono unmaintained
warning. Its native interoperability gate nevertheless failed: the fictional
XML string `Résumé & <item>` returned as `item`. The selected bridge correctly
refused that changed object. The candidate provider's **whole workspace lock**
still reported 36 vulnerabilities and 24 warnings; the subset result is not a
clean audit of the whole workspace. Exact machine-readable receipts are private
under `~/.aegis-workbench/evaluations/motion-rust4pm-20261209/`:

- `candidate-bridge-audit.json`, SHA-256 `318805fc26c93dfbd55912c937a1dbbf39bfea4abd7f2386b2d0bc5f65cb9426`.
- `provider-workspace-audit.json`, SHA-256 `c2fc04378cceff171e71cc9277177b8e1c9fab30da9291246091a4fe0b697b9b`.
- `provider-update-candidate.patch`, SHA-256 `a9b056281e88464a94755996605134e09b1a6ed359f3167b4abeda07144137ba`.

## Bounded next repair

1. Inspect the provider's XML event handling for split text and entity-reference
   events under the patched parser. Add independent synthetic known answers for
   escaped Unicode, multiple text chunks, empty string versus null, object and
   event attributes, and XES/PNML imports. Preserve all existing tests.
2. Repair the separately reproduced SQLite boolean loss in the provider, with
   true, false, absent values and qualified relationship roundtrips. Keep
   Motion's fail-closed checks until the updated provider passes them.
3. Resolve the provider workspace's remaining audited dependency findings with
   its actual feature graph and normal security gate. Preserve the distinction
   between optional workspace dependencies and the bridge's selected lock;
   neither scope should be represented as the other. Reassess the chrono warning.
4. Rebuild from an immutable provider revision, repeat the Motion native
   alignment and XES/OCEL known answers and negative cases, audit the resulting
   exact lock without exemptions, and run the provider's affected tests and the
   Workbench integration test. Qualify other platforms separately.

After a reviewed provider revision is actually available to consumers, update
Motion's Git dependency and lock together, rerun the gates and record the new
binary hash and result. No provider source, lock or finding has been suppressed.
The two unsuccessful upgrade attempts ended this automatic repair cycle; this
proposal records the next bounded work without claiming an operational fix.
