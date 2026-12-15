# Workbench integration on 15 December 2026

Close the [roadmap milestone](../../plan.md) for Archive and the six
Workbench branches received in PRs #145 and #146. Preserve each source
history and bind the results to the revisions that ran the checks.

## Acceptance

1. Verify that both merges preserved their reviewed trees and that all
   branch tips are ancestors of the receiving revision.
2. Account for required checks, conditional skips, security decisions and
   post-merge runs for each PR.
3. Exercise the four modules together after the local Archive recovery
   correction. Keep its evidence separate from the earlier hosted results.
4. Record findings, fixes, rollback points and remaining qualification limits.

Device policy, distribution, accessibility, optional providers and release
decisions retain their own acceptance criteria.
