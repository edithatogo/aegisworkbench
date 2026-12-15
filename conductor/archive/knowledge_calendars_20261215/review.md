# Review Report: Knowledge calendars and provenance

## Summary

Two read-only reviewers approved the local calendar and withdrawal fixes
in `30f6a68` after reproducing failures on `1598474`.

## Verification Checks

- [x] **Plan Compliance** The [module plan](../../../modules/aegis-knowledge/conductor/plan.md)
  retains qualification of the final build and actual target devices.
- [x] **Style Compliance** The worker reuses the pinned iCalendar provider.
  Local changes share the existing batch transaction. No new dependency.
- [x] **New Tests** Seven [calendar cases](../../../modules/aegis-knowledge/tests/test_ics_provider.py)
  and two [withdrawal cases](../../../modules/aegis-knowledge/tests/test_source_provenance.py)
  failed before their respective fixes and passed afterward.
- [x] **Test Coverage** Fictional inputs cover both daylight-saving transitions,
  additions, exclusions, cancellations, point events, invalid times, a
  concurrent checkpoint update and a manifest larger than 1 MiB. Existing
  tests cover stale snapshots, exact retries, transitive withdrawal and
  the [Motion and Forge integration](../../../tests/test_shared.py).
- [x] **Test Results** On macOS ARM64 with Python 3.15.3, all 58 Knowledge
  tests passed with the isolated provider. At `8848c8c`, the four module
  trees verified and 66 Workbench tests passed. The Windows batch launcher
  test requires a Windows interpreter.

## Findings

### High — the display timezone changed explicit UTC recurrences

The [worker](../../../modules/aegis-knowledge/optional/ical/worker.py)
at lines 58–93 of `1598474` passed the calendar timezone into expansion.
A 09:00 UTC series shifted by an hour and a March exclusion stopped matching.
The fix sets aside the declared zone for date-only entries, validates every
addition and exclusion, and uses the original occurrence as the anchor for
a cancellation without a start.

```diff
-        calendar_zone = zoneinfo.ZoneInfo(str(calendar.get('X-WR-TIMEZONE', '')))
+        calendar_zone = zoneinfo.ZoneInfo(str(calendar.pop('X-WR-TIMEZONE', '')))
```

### High — invalid intervals became busy time

At the same location the provider reordered a reversed interval. A generated
02:30 in a spring daylight-saving gap also shifted to a different time.
The worker now checks source intervals before expansion and verifies local
times by converting to UTC and back. If that fails, the selected calendar
reports unknown coverage. The provider's default end preserves a 25-hour
autumn day and gives a timed point event no busy duration.

### High — a withdrawal could rewind an acquisition checkpoint

[Knowledge](../../../modules/aegis-knowledge/knowledge.py) lines 136–137,
422 and 460 read the checkpoint twice. A second connection could advance
it while leaving the reviewed source records unchanged. Local writes now
preserve one captured checkpoint and the existing transaction refuses
a concurrent change. An explicit acquisition can still supply its next
cursor, including a null value.

```diff
-        batch = new_batch(self, source, [], observed_at, after=self.cursor(source), removed=sorted(expected))
+        batch = new_batch(self, source, [], observed_at, removed=sorted(expected))
```

### Medium — the CLI rejected its own source manifest

At line 1357 a valid 260-record manifest exceeded the 1 MiB input cap.
The CLI now applies the same 32 MiB bound to manifest input and batch
processing. A reviewed withdrawal still checks the collection, source,
digest and every selected revision.

## Boundaries and rollback

The [hosted module matrix](https://github.com/edithatogo/aegisworkbench/actions/runs/49436823533)
passed provider setup and Knowledge acceptance on Linux, macOS and Windows
at `c6a4a56`. New source requires its own security review and hosted checks.
The pre-review snapshot is `8aad899`. Reverting `30f6a68` restores the prior
implementation without a database migration. Preserve private records and
checkpoints. No live source, account or device operation was performed.
