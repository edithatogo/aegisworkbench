"""Fictional offline iCalendar import and revision-bound calendar coverage."""
import importlib.util
import os
from pathlib import Path
import json
import subprocess
import sys
from unittest.mock import patch
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('knowledge_ics_test', ROOT / 'knowledge.py')
k = importlib.util.module_from_spec(spec)
spec.loader.exec_module(k)
ARCHIVE = ROOT.parent / 'aegisarchive'
PROVIDER = os.environ.get('AEGIS_ICS_PYTHON')
WHEN = '2026-01-01T00:00:00Z'

ICS = '''BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Aegis//Fictional test//EN
BEGIN:VEVENT
UID:weekly@example.invalid
DTSTAMP:20260101T000000Z
DTSTART;TZID=America/New_York:20260301T090000
DTEND;TZID=America/New_York:20260301T100000
RRULE:FREQ=WEEKLY;COUNT=5
EXDATE;TZID=America/New_York:20260322T090000
SUMMARY:Fictional meeting
END:VEVENT
BEGIN:VEVENT
UID:weekly@example.invalid
DTSTAMP:20260101T000000Z
RECURRENCE-ID;TZID=America/New_York:20260315T090000
DTSTART;TZID=America/New_York:20260315T110000
DTEND;TZID=America/New_York:20260315T120000
SUMMARY:Moved meeting
END:VEVENT
BEGIN:VEVENT
UID:weekly@example.invalid
DTSTAMP:20260101T000000Z
RECURRENCE-ID;TZID=America/New_York:20260329T090000
DTSTART;TZID=America/New_York:20260329T090000
DTEND;TZID=America/New_York:20260329T100000
STATUS:CANCELLED
SUMMARY:Cancelled meeting
END:VEVENT
END:VCALENDAR
'''.replace('\n', '\r\n').encode()


@unittest.skipUnless(PROVIDER, 'isolated hash-locked iCalendar provider not selected')
class ICalendarProvider(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.path = self.root / 'fictional.ics'
        self.path.write_bytes(ICS)
        self.collection = k.Collection(self.root / 'data', 'calendar', ARCHIVE)
        self.addCleanup(self.collection.close)

    def import_file(self):
        return k.import_ics(self.collection, self.path, WHEN, ics_python=PROVIDER)

    def report(self, provider=PROVIDER):
        return self.collection.calendar_window('2026-03-01T00:00:00Z',
            '2026-04-01T00:00:00Z', ics_python=provider)

    def test_dst_exdate_moved_and_cancelled_occurrence(self):
        self.import_file()
        report = self.report()
        self.assertEqual(report['busy_intervals'], [
            ['2026-03-01T14:00:00+00:00', '2026-03-01T15:00:00+00:00'],
            ['2026-03-08T13:00:00+00:00', '2026-03-08T14:00:00+00:00'],
            ['2026-03-15T15:00:00+00:00', '2026-03-15T16:00:00+00:00']])
        self.assertEqual(report['unknown_events'], [])
        self.assertFalse(report['availability_confirmed'])
        self.assertEqual(report['coverage']['intersecting_blocked_events'], 3)
        self.assertEqual(len(report['evidence']), 1)
        self.assertEqual(report['evidence'][0]['revision'], next(iter(self.collection.active().values()))['revision'])

    def test_missing_provider_is_unknown_and_withdrawal_is_revision_bound(self):
        self.import_file()
        before = self.report()
        missing = self.report(None)
        self.assertEqual(missing['busy_intervals'], [])
        self.assertEqual(missing['unknown_events'][0]['reason'], 'ics_provider_not_selected')
        old = before['evidence'][0]
        self.path.write_bytes(ICS.replace(b'Fictional meeting', b'Revised meeting'))
        self.import_file()
        with self.assertRaisesRegex(ValueError, 'withdrawal_revision_conflict'):
            self.collection.withdraw(old['id'], old['revision'], WHEN)
        updated = self.report()
        self.assertNotEqual(before['snapshot_sha256'], updated['snapshot_sha256'])
        current = updated['evidence'][0]
        self.collection.withdraw(current['id'], current['revision'], WHEN)
        self.assertEqual(self.report()['busy_intervals'], [])
        self.assertTrue(self.path.exists())

    def test_invalid_calendar_refuses_before_replacing_current_record(self):
        self.import_file()
        before = self.report()['snapshot_sha256']
        self.path.write_bytes(b'not an icalendar file')
        with self.assertRaises(ValueError):
            self.import_file()
        self.assertEqual(before, self.report()['snapshot_sha256'])

    def test_floating_or_unbounded_high_frequency_is_explicitly_unknown(self):
        floating = ICS.replace(b'DTSTART;TZID=America/New_York:20260301T090000', b'DTSTART:20260301T090000')
        self.path.write_bytes(floating)
        self.import_file()
        self.assertTrue(self.report()['unknown_events'])
        dense = ICS.replace(b'RRULE:FREQ=WEEKLY;COUNT=5', b'RRULE:FREQ=MINUTELY;COUNT=50000')
        self.path.write_bytes(dense)
        self.import_file()
        report = self.report()
        self.assertEqual(report['busy_intervals'], [])
        self.assertEqual(report['unknown_events'][0]['reason'], 'ics_occurrence_limit')

    def test_cli_import_and_window_use_selected_provider(self):
        command = [sys.executable, '-I', '-B', str(ROOT/'knowledge.py'), '--data-root',
                   str(self.root/'cli-data'), '--archive-root', str(ARCHIVE), '--collection', 'fictional']
        imported = subprocess.run(command + ['import-ics', str(self.path), '--observed-at', WHEN,
            '--ics-python', PROVIDER], capture_output=True, text=True, timeout=30)
        self.assertEqual(imported.returncode, 0, imported.stderr)
        self.assertEqual(json.loads(imported.stdout)['records'], 1)
        viewed = subprocess.run(command + ['calendar-window', '2026-03-01T00:00:00Z',
            '2026-04-01T00:00:00Z', '--ics-python', PROVIDER], capture_output=True, text=True, timeout=30)
        self.assertEqual(viewed.returncode, 0, viewed.stderr)
        self.assertEqual(json.loads(viewed.stdout)['busy_seconds'], 10800)

    def test_unsupported_busy_component_is_not_an_empty_success(self):
        value = ICS.replace(b'END:VCALENDAR', b'BEGIN:VFREEBUSY\r\nUID:busy\r\nEND:VFREEBUSY\r\nEND:VCALENDAR')
        self.path.write_bytes(value)
        self.import_file()
        report = self.report()
        self.assertEqual(report['busy_intervals'], [])
        self.assertEqual(report['unknown_events'][0]['reason'], 'ics_unsupported_component')

    def test_event_starting_before_window_remains_busy_inside_it(self):
        event = (b'BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nUID:boundary\r\n'
                 b'DTSTART:20260228T233000Z\r\nDURATION:PT1H\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n')
        self.path.write_bytes(event)
        self.import_file()
        self.assertEqual(self.report()['busy_intervals'],
                         [['2026-03-01T00:00:00+00:00','2026-03-01T00:30:00+00:00']])

    def test_all_day_recurrence_uses_declared_timezone_across_dst(self):
        event = (b'BEGIN:VCALENDAR\r\nVERSION:2.0\r\nX-WR-TIMEZONE:America/New_York\r\n'
                 b'BEGIN:VEVENT\r\nUID:days\r\nDTSTART;VALUE=DATE:20260308\r\n'
                 b'DTEND;VALUE=DATE:20260309\r\nRRULE:FREQ=WEEKLY;COUNT=2\r\n'
                 b'EXDATE;VALUE=DATE:20260315\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n')
        self.path.write_bytes(event)
        self.import_file()
        report = self.report()
        self.assertEqual(report['busy_intervals'],
                         [['2026-03-08T05:00:00+00:00','2026-03-09T04:00:00+00:00']])
        self.assertEqual(report['busy_seconds'], 23*3600)
        self.path.write_bytes(event.replace(b'X-WR-TIMEZONE:America/New_York\r\n', b''))
        self.import_file()
        self.assertEqual(self.report()['unknown_events'][0]['reason'], 'ics_floating_or_all_day')

    def test_all_day_nonexistent_midnight_is_unknown(self):
        event = (b'BEGIN:VCALENDAR\r\nVERSION:2.0\r\nX-WR-TIMEZONE:America/Havana\r\n'
                 b'BEGIN:VEVENT\r\nUID:day\r\nDTSTART;VALUE=DATE:20260308\r\n'
                 b'DTEND;VALUE=DATE:20260309\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n')
        self.path.write_bytes(event)
        self.import_file()
        report = self.report()
        self.assertEqual(report['busy_intervals'], [])
        self.assertEqual(report['unknown_events'][0]['reason'], 'ics_ambiguous_calendar_midnight')

    def test_withdrawal_during_expansion_refuses_stale_calendar_report(self):
        self.import_file()
        current = next(iter(self.collection.active().values()))
        original = k.ics_provider
        other = k.Collection(self.root/'data', 'calendar', ARCHIVE)
        self.addCleanup(other.close)
        def withdraw_during_expansion(*args, **kwargs):
            result = original(*args, **kwargs)
            other.withdraw(current['record_id'], current['revision'], '2026-01-02T00:00:00Z')
            return result
        with patch.object(k, 'ics_provider', side_effect=withdraw_during_expansion):
            with self.assertRaisesRegex(ValueError, 'records_changed_during_calendar_window'):
                self.report()


if __name__ == '__main__':
    unittest.main()
