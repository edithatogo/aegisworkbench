"""Bounded offline iCalendar adapter, run by an explicitly selected interpreter."""
import base64
from datetime import datetime, timezone
from importlib.metadata import version
import json
import sys
import zoneinfo

EXPECTED = {'icalendar':'7.3.3', 'recurring-ical-events':'3.10.0',
            'python-dateutil':'4.0.0', 'tzdata':'2026.6',
            'x-wr-timezone':'2.0.1', 'click':'8.5.1'}
LIMIT = 2000


def run(request):
    if sys.version_info[:3] != (3, 15, 2) or any(version(name) != expected for name, expected in EXPECTED.items()):
        raise ValueError('ics_provider_version_mismatch')
    # Use the installed, pinned tzdata instead of host-specific zoneinfo files.
    zoneinfo.reset_tzpath(())
    from icalendar import Calendar
    import recurring_ical_events

    raw = base64.b64decode(request['calendar'], validate=True)
    if len(raw) > 262144:
        raise ValueError('ics_source_limit')
    calendar = Calendar.from_ical(raw)
    if calendar.name != 'VCALENDAR' or any(item.errors for item in calendar.walk()):
        raise ValueError('invalid_ics_calendar')
    events = calendar.walk('VEVENT')
    if len(events) > LIMIT:
        raise ValueError('ics_component_limit')
    identities = set()
    for event in events:
        uid = str(event.get('UID', ''))
        if not uid or len(uid) > 4096:
            raise ValueError('invalid_ics_uid')
        recurrence_id = event.get('RECURRENCE-ID')
        identity = (uid, recurrence_id.to_ical() if recurrence_id else b'')
        if identity in identities:
            raise ValueError('duplicate_ics_event')
        identities.add(identity)
    if request['operation'] == 'validate':
        return {'ok':True, 'components':len(events)}
    if request['operation'] != 'expand':
        raise ValueError('invalid_ics_operation')
    if calendar.walk('VFREEBUSY'):
        return {'ok':False, 'reason':'ics_unsupported_component'}
    # A floating/all-day or malformed component cannot safely contribute a
    # timed interval. Leave the whole source explicitly unknown.
    for event in events:
        for field in ('DTSTART', 'DTEND'):
            value = event.get(field)
            if value is None and field == 'DTEND' and event.get('DURATION') is not None:
                continue
            moment = getattr(value, 'dt', None)
            if not isinstance(moment, datetime) or moment.tzinfo is None or moment.utcoffset() is None:
                return {'ok':False, 'reason':'ics_floating_or_all_day'}
        recurrence_id = event.get('RECURRENCE-ID')
        if recurrence_id is not None:
            moment = getattr(recurrence_id, 'dt', None)
            if not isinstance(moment, datetime) or moment.tzinfo is None or moment.utcoffset() is None:
                return {'ok':False, 'reason':'ics_floating_or_all_day'}
    lo = datetime.fromisoformat(request['start'])
    hi = datetime.fromisoformat(request['end'])
    pages = recurring_ical_events.of(calendar, skip_bad_series=False).paginate(
        LIMIT + 1, earliest_end=lo, latest_start=hi)
    page = next(pages, None)
    if page is None:
        return {'ok':True, 'intervals':[]}
    if len(page) > LIMIT or page.has_next_page():
        return {'ok':False, 'reason':'ics_occurrence_limit'}
    intervals = []
    for event in page:
        if str(event.get('STATUS', '')).upper() == 'CANCELLED' or str(event.get('TRANSP', '')).upper() == 'TRANSPARENT':
            continue
        start = event['DTSTART'].dt
        end = event['DTEND'].dt
        if (not isinstance(start, datetime) or not isinstance(end, datetime)
                or start.tzinfo is None or end.tzinfo is None):
            return {'ok':False, 'reason':'ics_floating_or_all_day'}
        start, end = start.astimezone(timezone.utc), end.astimezone(timezone.utc)
        if end <= start:
            return {'ok':False, 'reason':'ics_invalid_interval'}
        if start < hi and end > lo:
            intervals.append([start.isoformat(), end.isoformat()])
    return {'ok':True, 'intervals':intervals}


if __name__ == '__main__':
    try:
        request = json.load(sys.stdin)
        print(json.dumps(run(request), separators=(',', ':')))
    except Exception:
        # Never echo source bytes or provider exception details.
        print(json.dumps({'ok':False, 'reason':'ics_provider_failed'}))
        sys.exit(2)
