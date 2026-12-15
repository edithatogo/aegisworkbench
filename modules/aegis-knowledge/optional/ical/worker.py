"""Bounded offline iCalendar adapter, run by an explicitly selected interpreter."""
import base64
from datetime import date, datetime, time, timedelta, timezone
from importlib.metadata import version
import json
import sys
import zoneinfo

EXPECTED = {'icalendar':'7.3.3', 'recurring-ical-events':'3.10.0',
            'python-dateutil':'4.0.0', 'tzdata':'2026.6',
            'x-wr-timezone':'2.0.1', 'click':'8.5.1'}
LIMIT = 2000


def unambiguous_midnight(day, zone):
    naive = datetime.combine(day, time.min)
    first = naive.replace(tzinfo=zone, fold=0)
    second = naive.replace(tzinfo=zone, fold=1)
    if (first.utcoffset() != second.utcoffset()
            or first.astimezone(timezone.utc).astimezone(zone).replace(tzinfo=None) != naive):
        return None
    return first


def run(request):
    if sys.version_info[:3] != (3, 15, 3) or any(version(name) != expected for name, expected in EXPECTED.items()):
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
    # A date-only event needs the source's declared calendar timezone. Never
    # guess one from the machine or the operator's location.
    try:
        calendar_zone = zoneinfo.ZoneInfo(str(calendar.get('X-WR-TIMEZONE', '')))
    except (ValueError, zoneinfo.ZoneInfoNotFoundError):
        calendar_zone = None
    has_all_day = False
    for event in events:
        start_value = getattr(event.get('DTSTART'), 'dt', None)
        is_all_day = isinstance(start_value, date) and not isinstance(start_value, datetime)
        if is_all_day:
            has_all_day = True
            if calendar_zone is None:
                return {'ok':False, 'reason':'ics_floating_or_all_day'}
        for field in ('DTSTART', 'DTEND'):
            value = event.get(field)
            if value is None and field == 'DTEND' and event.get('DURATION') is not None:
                continue
            moment = getattr(value, 'dt', None)
            valid_date = is_all_day and isinstance(moment, date) and not isinstance(moment, datetime)
            valid_time = not is_all_day and isinstance(moment, datetime) and moment.tzinfo is not None and moment.utcoffset() is not None
            if not (valid_date or valid_time):
                return {'ok':False, 'reason':'ics_floating_or_all_day'}
        recurrence_id = event.get('RECURRENCE-ID')
        if recurrence_id is not None:
            moment = getattr(recurrence_id, 'dt', None)
            valid_date = is_all_day and isinstance(moment, date) and not isinstance(moment, datetime)
            valid_time = not is_all_day and isinstance(moment, datetime) and moment.tzinfo is not None and moment.utcoffset() is not None
            if not (valid_date or valid_time):
                return {'ok':False, 'reason':'ics_floating_or_all_day'}
    lo = datetime.fromisoformat(request['start'])
    hi = datetime.fromisoformat(request['end'])
    margin = timedelta(days=2) if has_all_day else timedelta(0)
    pages = recurring_ical_events.of(calendar, skip_bad_series=False).paginate(
        LIMIT + 1, earliest_end=lo-margin, latest_start=hi+margin)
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
        if (isinstance(start, date) and not isinstance(start, datetime)
                and isinstance(end, date) and not isinstance(end, datetime) and calendar_zone):
            start = unambiguous_midnight(start, calendar_zone)
            end = unambiguous_midnight(end, calendar_zone)
            if start is None or end is None:
                return {'ok':False, 'reason':'ics_ambiguous_calendar_midnight'}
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
