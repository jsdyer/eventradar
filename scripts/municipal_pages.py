"""Publish city guides with actual dated rows and editable searches."""
from collections import Counter
from datetime import datetime
from html import escape
from urllib.parse import urlencode
import json

from municipal_events import SOURCES, EDMONTON_TERMS


def render(folder, write_page):
    pages = []
    for key, (city, directory, zone) in SOURCES.items():
        source = json.loads((folder/'data'/f'{key}.json').read_text())
        meta, events = source['meta'], source['events']
        def search(q=''):
            return '/eventradar/?' + escape(urlencode({'city':key,'q':q,'when':'all'}),quote=True) + '#workbench'
        title = f'{city} municipal events calendar'
        path = f'results/{city.lower()}-municipal-events/'
        description = (f"{len(events)} City of {city} calendar entries overlap the saved window "
                       f"from {meta['first']} through {meta['last']}.")
        categories = Counter(row['category'] for row in events)
        cat_links = ''.join(f'<li><a href="{search(label)}">{escape(label)}</a> · {count}</li>' for label,count in categories.most_common())
        listings = []
        for row in events[:30]:
            day = row['day'] if row['lastDay']==row['day'] else f"{row['day']} to {row['lastDay']}"
            hour = datetime.fromisoformat(row['start']).strftime('%I:%M %p').lstrip('0') if row['start'] else 'Check hours with the organizer'
            url = row['organizer'] or row['url']
            details = ' · '.join(filter(None,(row['venue'],row['neighbourhood'],row['category'])))
            listings.append(f'<li><a href="{escape(url,quote=True)}">{escape(row["title"])}</a> · {day} · {hour}<br>{escape(details)}</li>')
        source_note = (
            'The city publishes individual occurrences in its monthly calendar. Entries with a missing or ambiguous local clock show the listing date. Follow the city’s event page for its hours.'
            if key=='whitehorse-civic' else
            f'Edmonton’s public events dataset includes the venue and neighbourhood where supplied. Multi-day entries show the published date range. Follow the organizer for daily hours. Data provided by the City of Edmonton under its <a href="{EDMONTON_TERMS}">Open Data Terms of Use</a>.'
        )
        body = f"""<p>{description} Times are local to {city}.</p>
<p><a href="{search()}">Search {city} listings and save an outing</a> · <a href="{directory}">Open the city’s source calendar</a></p>
<section class="panel"><h2>Browse by event category</h2><ul>{cat_links}</ul></section>
<section class="panel"><h2>Listings in the saved calendar</h2><p>Showing {len(listings)} of {len(events)} entries. The search hides dates that have passed in {city}.</p><ul>{''.join(listings)}</ul></section>
<section class="panel"><h2>Source and dates</h2><p>{source_note}</p><p>Snapshot checked {meta['checked_at'][:10]} UTC. Listings may change after this check. Check prices, registration and closures directly with the organizer.</p></section>"""
        write_page(folder,path,title,description,body)
        pages.append((path,title,description))
    return pages
