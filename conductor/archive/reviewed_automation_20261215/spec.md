# Reviewed Automation acceptance

Follow the [Forge plan](../../../modules/aegis-forge/conductor/plan.md).
Review the original implementation from `ecebdeb` through `9d7e6d4` and
the later Windows identity and packaging corrections in `d9ba194`.

1. Verify the simulation of a selected local file without executing commands
   or reserving attempts. Keep workspace, application and ledger state separate.
2. Test plan and receipt integrity, stale inputs, duplicate attempts and
   partial or ambiguous effects. Preserve every existing receipt.
3. Require separate review for recovery and compensation. Recheck the
   selected file, assessment and prior attempt. Stop ordered workflows
   before an unreviewed or conflicting effect.
4. Verify receipt exchange, the Forge package and the Workbench journey.
   Check recorded sandbox and provider evidence against its original scope.
   Retain live browser, desktop, managed-device and wider destination
   qualifications in Forge. Use fictional local effects only.
