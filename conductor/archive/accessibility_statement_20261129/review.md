# Review Report: Accessibility statement

## Summary

The statement is discoverable on GitHub and the local reporting instructions now agree, with one historical exception to AC3.

## Verification Checks

- [x] **Plan Compliance** — T1 reconciles the [posted statement and its review](../../verification.md#accessibility-statement--15-december-2026). AC1 and AC2 are met. AC3 is partial because the local checks were documented after the merge.
- [x] **Style Compliance** — Used descriptive links, semantic headings and plain instructions. Preserved the WCAG 2.2 Level AA target and unassessed status.
- [x] **New Tests** — Checked the published GitHub link, statement identity, issue template metadata, reporting instructions, privacy guidance, private route and local links with a local verification script. No application test or dependency changed.
- [x] **Test Coverage** — Checked the default branch and the local changes separately. Both GitHub forms redirected signed-out readers to sign-in. No report was submitted. These checks cannot qualify assistive technology.
- [x] **Test Results** — All 15 route and content checks passed after the corrections. At `9f4f7c5`, 87 Workbench tests passed and the Windows batch test required a Windows interpreter. The Archive baseline, profile, leak and staged checks passed.

## Findings

Locations refer to `0c651b3`. The reporting fixes are in `c79dd54`.

### Medium — People reporting a barrier were asked for unrelated capture data

- **File** — `ACCESSIBILITY.md` lines 17–28, `SUPPORT.md` lines 3–17 and `.github/ISSUE_TEMPLATE/bug_report.md` lines 3–27.
- **Context** — The template assumed a capture profile and mouse clicks. Support requested console logs. The template supplied a different title prefix and the root diagnostic link pointed to a missing file.
- **Applied fix** — Accept a short barrier description, explain which title prefix to replace and keep optional details separate. Link to the Archive module’s diagnostics only for capture problems.

```diff
-1. Launch AegisArchive using '...'
-2. Select profile '...'
-3. Click on '....'
-4. See error
+Which task were you trying to complete? What happened and what did you expect?
```

### Medium — Reporting links used the previous repository name

- **File** — `.github/ISSUE_TEMPLATE/config.yml` lines 3 and 6 and `SECURITY.md` line 14.
- **Context** — The chooser and security policy relied on redirects. GitHub reports that private vulnerability reporting is enabled for Workbench.
- **Applied fix** — Use the canonical support and private reporting URLs. Reporting policy, permissions and security checks are unchanged.

```diff
-    url: https://github.com/edithatogo/aegisarchive/security/advisories/new
+    url: https://github.com/edithatogo/aegisworkbench/security/advisories/new
```

### Medium — An empty review list left the original review unaccounted for

- **File** — `conductor/tracks/accessibility_statement_20261129/plan.md` lines 5–10 before archival.
- **Context** — The [review receipt](https://github.com/edithatogo/aegisworkbench/pull/115#issuecomment-7255470921) is a comment tied to the final PR head. The [local checks](https://github.com/edithatogo/aegisworkbench/pull/115#issuecomment-7287826922) are retrospective. Neither establishes a submitted approval or a full pre-merge panel.
- **Applied fix** — Preserve the original [blocked event](evidence.jsonl), record both receipts and distinguish review timing from the later verification.

```diff
-  - Match the baseline, leak and contribution checks and the independent review to the reviewed change. The pull request showed no submitted reviews when checked on 8 December 2026.
+  - Matched the independent review comment and retrospective local checks to `2fa1740`. The historical pre-merge exception remains.
```

## Decision and rollback

The reporting reviewer confirmed AC1 and AC2 after the corrections. The evidence reviewer supported archiving T1 with the AC3 exception. The [beta ledger](../../beta-readiness.md#qualification-and-release-gates) retains the product assessment. No change to main, a security setting or a release is implied.

To withdraw the reporting edits, revert `c79dd54` on a review branch and repeat the route checks. Preserve the evidence log and record the reason for reopening the track.
