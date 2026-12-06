"""Render dated, crawlable results from the same library file the browser uses."""
from collections import Counter
from datetime import date, datetime
from html import escape
from pathlib import Path
from urllib.parse import urlencode
import json

from municipal_pages import render as render_municipal
from library_programs import BOOKING, CATALOGUE, LICENCE

ROOT_URL = "https://coolcode.ca/eventradar/"
RESULTS = "results/"
TORONTO = RESULTS + "toronto-library-programs/"


def page(folder, path, title, description, body):
    canonical = ROOT_URL + path
    dest = folder / path / "index.html"
    dest.parent.mkdir(exist_ok=True, parents=True)
    dest.write_text(f'''<!doctype html><html lang="en-CA"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)} | Event Radar</title>
<meta name="description" content="{escape(description, quote=True)}"><link rel="canonical" href="{canonical}">
<link rel="stylesheet" href="/eventradar/style.css">
<script defer src="/assets/tool-finder.js" referrerpolicy="no-referrer"></script></head><body>
<a class="skip" href="#main">Skip to results</a><header class="masthead"><div class="site"><a class="brand" href="/eventradar/">Event Radar</a><a href="/">CoolCode.ca</a></div></header>
<main id="main" class="site"><h1>{escape(title)}</h1>{body}</main></body></html>''', encoding="utf-8")


def search(text=""):
    return '/eventradar/?' + escape(urlencode({'city':'toronto-library', 'q':text} if text else {'city':'toronto-library'}), quote=True) + '#workbench'


def render_library(folder):
    data = json.loads((folder/'data/toronto-library.json').read_text())
    meta, events = data['meta'], data['events']
    first = date.fromisoformat(meta['first']).strftime('%B %d, %Y')
    last = date.fromisoformat(meta['last']).strftime('%B %d, %Y')
    by_type = Counter(kind for event in events for kind in event['types'])
    totals = ''.join(f'<li><a href="{search(kind)}">{escape(kind)}</a> · {n:,} listings</li>' for kind,n in by_type.most_common(5))
    examples = []
    seen = set()
    for event in events:
        if event['status'] not in ('active','upcoming') or event['title'] in seen or not event['venues']:
            continue
        if event['day'] <= meta['first'] or event['full'] or event['registrationClosed']:
            continue
        seen.add(event['title'])
        clock = datetime.fromisoformat(event['start']).strftime('%I:%M %p').lstrip('0') if event['start'] else 'Time unlisted'
        place = ' / '.join(event['venues'])
        examples.append(f'<li><a href="{BOOKING}{event["id"]}">{escape(event["title"])}</a> · {escape(place)} · {event["day"]}, {clock}</li>')
        if len(examples) == 5:
            break
    title = 'Toronto Public Library branch programs and events'
    summary = f'{len(events):,} distinct library listings start between {first} and {last} in this snapshot. One program may appear on several dates.'
    body = f'''<p>{summary} Search by branch, title, activity, audience or language. Times use Toronto local time.</p>
<p><a href="{search()}">Search Toronto Public Library programs</a> · <a href="https://tpl.bibliocommons.com/v2/events">Open the library’s current calendar</a></p>
<section class="panel"><h2>Activities in this edition</h2><ul>{totals}</ul><p>A program can have several activity labels. These counts overlap.</p></section>
<section class="panel"><h2>Upcoming examples from the snapshot</h2><ul>{''.join(examples)}</ul><p>Check the individual program for the date, location and registration status before going. The library can change a listing after this snapshot.</p></section>
<section class="panel"><h2>Coverage and source</h2><p>The collector checked the library feed on {meta["checked_at"][:10]}. It counts each event ID once and retains every location label supplied for that ID. Events outside the published branch feed and programs starting outside this window are outside the count. {meta["ambiguous_rows"]} source rows had conflicting start dates in this window and were omitted.</p>
<p><a href="{CATALOGUE}">Toronto Public Library branch programs and events feed</a>. Contains information licensed under the <a href="{LICENCE}">Open Government Licence – Toronto</a>.</p></section>'''
    page(folder, TORONTO, title, summary, body)
    summaries=[(TORONTO,title,summary),*render_municipal(folder,page)]
    links=''.join(f'<li><a href="{ROOT_URL}{path}">{escape(name)}</a> · {escape(description)}</li>' for path,name,description in summaries)
    page(folder, RESULTS, 'Canadian event calendars and saved results',
         'Find Toronto library programs and official event listings for Edmonton and Whitehorse.',
         f'<ul>{links}</ul><p><a href="/eventradar/">Choose a city or import a calendar in Event Radar</a>.</p>')
    paths=[ROOT_URL, ROOT_URL+RESULTS, *[ROOT_URL+entry[0] for entry in summaries]]
    (folder/'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + ''.join(f'<url><loc>{url}</loc></url>' for url in paths) + '</urlset>\n')
