# Workbench workflow

## Select the right scope

Use the [root registry](./tracks.md) for Workbench tracks. Use the
[delivery roadmap](./plan.md) and [beta ledger](./beta-readiness.md) for suite
milestones and release acceptance. The roadmap includes historical milestones.
For module work, follow the module's planning link in the [index](./index.md).

## Track and verify work

1. Follow the [repository instructions](../AGENTS.md) and
   [contribution guide](../CONTRIBUTING.md) for ownership and checkout safety.
2. Give each root track a directory under [tracks/](./tracks/) with an index
   linking its specification and implementation plan. Link that index from the
   root registry. Use `[ ]`, `[~]` and `[x]` for pending, in-progress and
   completed work. Record blockers next to the task that needs a decision or
   evidence.
3. Reproduce the problem, make the smallest repair and verify the affected paths
   with fictional data. For cross-module acceptance, use the qualified repo
   interpreter and the root test command in the
   [module acceptance workflow](../.github/workflows/acceptance.yml).
4. Keep the plan and registry consistent with observed completion. Record the
   revision, checks, limitations and rollback in the track evidence or
   [Workbench verification ledger](./verification.md). Retain historical
   receipts and record hosted and native acceptance at their own scope.
