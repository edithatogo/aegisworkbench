# Distribution and release review

## Summary

Both read-only reviewers approved the local engineering archive after the fixes in `9bc3007`. The Archive reviewer confirmed the relative-path fix in `29fc1c1`. Release remains on hold.

## Verification Checks

- [x] **Plan Compliance** — Checked the [specification](spec.md) against the [original plan](history.md), package contents and platform receipts. The [beta ledger](../../beta-readiness.md#qualification-and-release-gates) retains the release conditions.
- [x] **Style Compliance** — Reused Workbench inventory checks, the existing Archive extractor and Forge receipts. Workflow lint and staged checks passed.
- [x] **New Tests** — Seven package tests plus additional metadata and relative-path cases.
- [x] **Test Coverage** — Checked revision changes, destination conflicts, selected input bytes, missing files, contradictory metadata, package isolation and incomplete runtime evidence. Compared repeated builds and extracted the resulting archives.
- [x] **Test Results** — At `29fc1c1`, 87 Workbench tests passed and the Windows command interpreter test skipped on macOS. Linux and macOS ARM64 passed the relocated synthetic journey. The [verification ledger](../../verification.md#distribution-and-release-review--15-december-2026) records results by revision.

## Findings

Line numbers refer to `864a587` except for the final follow-up.

### High — A verifier could run code from the package under inspection

- **File** — `scripts/portable_bundle.py` lines 134–159 and `workbench.py` lines 71–104.
- **Context** — Verification imported the candidate’s own Python module. A self-consistent inventory could also omit required payloads or misstate the build.
- **Applied fix** — Use the trusted verifier. Parse one checked manifest, validate required files and licence digests, and compare builder fields and module identities with the source inventory. Keep the expected digest independent of the package.

```diff
-    app=root/'application';workbench=load('aegis_packaged_workbench',app/'workbench.py')
-    verification=workbench.verify()
+    app=root/'application'
+    verification=source_builder.workbench.verify(export_root=app)
```

### High — Checked inputs could differ from packaged bytes

- **File** — `scripts/build_bundle.py` lines 20–33 and 56–86, `scripts/portable_bundle.py` lines 199–232, and `.github/workflows/release.yml` line 50.
- **Context** — The exporter reopened HEAD and could reuse a newly created directory. The builder checked the runtime and licences before reopening the originals. The release job verified staging only.
- **Applied fix** — Reserve a new destination, export one commit, recheck the checkout, extract a checked private copy and write the verified licence bytes. Compare the extracted archive with staging and the workflow revision.

```diff
-    export(ROOT, destination)
+    export(ROOT, destination, revision)
+    if workbench.git('rev-parse', 'HEAD') != revision or workbench.verify() != verification:
+        raise ValueError('source_revision_changed')
```

### High — The launcher could verify another package or write inside its runtime

- **File** — `scripts/portable_bundle.py` line 181 and `workbench.py` line 141.
- **Context** — The shell forwarded a second package selector. The working data boundary covered only the application subdirectory.
- **Applied fix** — Restrict verification arguments and reject resolved data paths within the entire package.

```diff
-    if path == ROOT or ROOT in path.parents:
+    portable = ROOT.name.casefold() == 'application' and (ROOT.parent / 'manifest.json').is_file()
+    if path.is_relative_to(ROOT.parent if portable else ROOT):
```

### Medium — Successful commands gave insufficient evidence of runtime behaviour

- **File** — `scripts/qualify_portable.py` lines 38–112 and `.github/workflows/portable-distribution.yml` lines 62–65.
- **Context** — A completion flag could conceal the wrong Motion output. The workflow also needed to bind the receipt to the selected archive.
- **Applied fix** — Check platform, launcher data root, revision map, exact fictional tasks and Archive help. Compare the receipt with the workflow commit and both hashes. Preserve the Forge duplicate and inventory checks.

```diff
-        if motion.get('status')!='complete':raise ValueError('motion_fixture_incomplete')
+        check_motion_fixture(motion,data)
```

### Low — A valid parent-relative path failed verification

- **File** — `workbench.py` lines 81–105 at `9bc3007`.
- **Context** — `--package ../macos-arm64-a` failed because the resolved file path was compared with an unresolved root.
- **Applied fix** — Refuse linked roots and ancestors before resolving the root. Verified the CLI and compared absolute and parent-relative results for valid and altered manifests.

```diff
+        root = root.resolve(strict=True)
```

## Decision and rollback

Archive the local changes. Keep the [release checks](../../plan.md#distribution-and-release--15-december-2026) open. The [operator guide](../../../docs/DISTRIBUTION.md) describes verification and the limits of the portable core.

Withdraw affected candidates if a check fails. Revert `29fc1c1` and then `9bc3007` on a review branch to recover the earlier implementation. Requalify inputs and runtimes before reuse. Preserve receipts, private data and prior editions.
