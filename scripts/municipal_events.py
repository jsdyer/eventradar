"""Collect dated rows from two municipal calendars, retaining their own local dates."""
from datetime import date, datetime, timedelta, timezone
from html import unescape
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo
import argparse
import json
import subprocess

from library_programs import save

ROOT = Path(__file__).resolve().parents[1]
EDMONTON = "https://data.edmonton.ca/Events/Public-Events-Calendar-Listings/64u3-c7bh"
EDMONTON_TERMS = "https://www.edmonton.ca/sites/default/files/public-files/documents/Web-version2.1-OpenDataAgreement.pdf"
WHITEHORSE = "https://www.whitehorse.ca/events/month/"
SOURCES = {
    'whitehorse-civic': ('Whitehorse', WHITEHORSE, 'America/Whitehorse'),
    'edmonton-civic': ('Edmonton', EDMONTON, 'America/Edmonton'),
}
WINDOW = 60


def fetch(url):
    with urlopen(Request(url, headers={'User-Agent': 'CoolCode Event Radar (+https://coolcode.ca/eventradar/)'}), timeout=45) as response:
        data = response.read(8_000_001)
    if len(data) > 8_000_000:
        raise ValueError('Municipal calendar exceeded the reviewed size')
    return data


def https(value):
    url = urlsplit(value or '')
    return value if url.scheme == 'https' and url.hostname and not url.username and not url.password else ''


def local_time(day, clock, zone):
    if not clock:
        return None
    for pattern in ('%I:%M %p', '%H:%M:%S', '%H:%M'):
        try:
            local = datetime.combine(day, datetime.strptime(clock.strip().upper(), pattern).time(), ZoneInfo(zone))
        except ValueError:
            continue
        return local.isoformat(timespec='seconds')
    raise ValueError(f'Unexpected published clock: {clock}')


def edmonton_rows(first, last):
    where = f"begins <= '{last}T23:59:59' AND (ends >= '{first}T00:00:00' OR begins >= '{first}T00:00:00')"
    url = 'https://data.edmonton.ca/resource/64u3-c7bh.json?' + urlencode({'$where':where, '$limit':5000, '$order':'begins,title,:id', '$select':'*, :id'})
    data = json.loads(fetch(url))
    if not isinstance(data,list) or len(data) == 5000:
        raise ValueError('Unexpected or truncated Edmonton result')
    for row in data:
        day = date.fromisoformat(row['begins'][:10])
        last_day = date.fromisoformat((row.get('ends') or row['begins'])[:10])
        single = day == last_day
        key = row[':id']
        yield {'id': key, 'day':str(day), 'lastDay':str(last_day), 'title':row['title'].strip(),
               'start':local_time(day,row.get('start_time'),'America/Edmonton') if single else None,
               'end':local_time(day,row.get('end_time'),'America/Edmonton') if single and row.get('start_time') else None,
               'venue':row.get('event_venue',''), 'neighbourhood':row.get('neighbourhood',''),
               'category':row.get('event_type','City event'), 'url':EDMONTON,
               'organizer':https((row.get('event_link') or {}).get('url')), 'status':'scheduled'}


def whitehorse_rows(first, last):
    month = first.replace(day=1)
    while month <= last:
        ics = fetch(f'{WHITEHORSE}{month:%Y-%m}/?ical=1')
        process = subprocess.run(['node', str(ROOT/'scripts/whitehorse_ical.mjs')], input=ics, capture_output=True)
        if process.returncode:
            raise ValueError('Whitehorse calendar could not be parsed: '+process.stderr.decode()[-600:])
        for row in json.loads(process.stdout):
            start, end = row['start'], row['end']
            day = date.fromisoformat(start['day'])
            last_day = date.fromisoformat(end['day']) if end else day
            if end and not end['clock'] and last_day>day:
                last_day -= timedelta(days=1)  # iCalendar all-day DTEND is exclusive.
            certain = start['zone']=='America/Whitehorse' and last_day == day
            url = https(row['url'])
            if urlsplit(url).hostname != 'www.whitehorse.ca' or not row['id']:
                raise ValueError('Unexpected Whitehorse event identity')
            yield {'id':row['id'],'day':str(day),'lastDay':str(last_day),'title':unescape(row['title']),
                   'start':local_time(day,start['clock'],'America/Whitehorse') if certain else None,
                   'end':local_time(day,end['clock'],'America/Whitehorse') if certain and end and end['zone']==start['zone'] else None,
                   'venue':unescape(row['venue'] or ''),'neighbourhood':'','category':unescape(row['category'] or 'City event'),
                   'url':url,'organizer':'','status':(row['status'] or 'scheduled').lower()}
        month = (month.replace(day=28)+timedelta(days=4)).replace(day=1)


def snapshot(rows, first, last, checked, key):
    events = {}
    for row in rows:
        if not row['title'] or not row['id'] or row['lastDay'] < row['day']:
            raise ValueError('Incomplete or reversed municipal event')
        if row['lastDay'] < str(first) or row['day'] > str(last):
            continue
        if row['end'] and (not row['start'] or row['end']<=row['start']):
            row['end']=None
        if row['id'] in events and row != events[row['id']]:
            raise ValueError('Conflicting municipal occurrence')
        events[row['id']]=row
    ordered=sorted(events.values(),key=lambda e:(e['day'],e['start'] or '',e['title'],e['id']))
    return {'meta':{'key':key,'first':str(first),'last':str(last),'checked_at':checked.isoformat(timespec='seconds'),'count':len(ordered)},'events':ordered}


def write_status(folder):
    editions={key:json.loads((folder/f'{key}.json').read_text())['meta'] for key in SOURCES}
    save(folder/'municipal-status.json',{
        'checked_at':min(edition['checked_at'] for edition in editions.values()),
        'sources':{key:{'checked_at':edition['checked_at'],'count':edition['count']} for key,edition in editions.items()},
    })


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--source', choices=SOURCES)
    args=parser.parse_args()
    checked=datetime.now(timezone.utc)
    folder=ROOT/'web/data'
    for key,(_,_,zone) in SOURCES.items():
        if args.source and args.source!=key:
            continue
        first=checked.astimezone(ZoneInfo(zone)).date()
        last=first+timedelta(days=WINDOW-1)
        collect=whitehorse_rows if key=='whitehorse-civic' else edmonton_rows
        data=snapshot(collect(first,last),first,last,checked,key)
        save(folder/f'{key}.json',data)
        print(key,data['meta']['count'])
    write_status(folder)
