# Event Radar

<!-- coolcode:guide -->
Choose a city and pick a bar to see the listings for that local date. The next seven days reflect the search and category. A multi-day listing counts on each covered date. Open the city calendars for Whitehorse or Edmonton, search Toronto Public Library programs or follow Langley venue links. Save showtimes across cities and download your plans before leaving the tab. Check availability with the organizer.
<!-- /coolcode:guide -->

[Browse upcoming events in Halifax](https://coolcode.ca/eventradar/?city=halifax).

Browse upcoming events in 37 Canadian cities across all ten provinces and three territories using [Has Things](https://hasthings.com/) city feeds. Choose a city grouped by province or territory, filter its showtimes, then add selections from several cities to one calendar. A URL such as [St. John’s](https://coolcode.ca/eventradar/?city=st-johns) opens its city directly. Langley has a venue-calendar directory. Listings can arrive with an unknown clock time, cancellation, postponement, or sellout. Verify details and availability with the organizer.

Data: Has Things (hasthings.com), [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). The browser requests only the selected city's JSON feed. Feed timestamps, window length and truncation come from the response. The default feeds can end early when 1,000 showtimes are reached. Counts and available dates vary by city. [Feed limits and licence](https://halifax.hasthings.com/feeds). Feed listing metadata and any exported selection retain source attribution. Weather and artwork are omitted. Langley coverage consists of linked venue pages and calendar files you provide. No automated retrieval is performed from the linked venue calendars.

## Plan a day out

Choose **This weekend** for the upcoming Saturday and Sunday. On Sunday it shows only Sunday. Dates use the event’s own timezone. **Local start** filters by time of day, including a 5 pm and later option. Multi-day, all-day and unknown-time entries appear under **No set time**. The optional **Hide ended and cancelled events** filter uses an explicit cancellation or end status or a recorded end time that has passed. An earlier start alone does not establish that the event is over.

Use **Pick a date** to search beyond the seven bars, within the dates a publisher supplies. **Clear day** restores your previous range. The seven bars reflect the start-time filter as well as the search and category. **Reset filters** keeps your calendar and plans. Use the **My plans** count on the listing strip to reach the calendar download at any time.

When a city feed cannot load, retry the current selection, open its directory or choose a saved calendar from the other cities. Switching calendars within the tab keeps your plans.

## Whitehorse and Edmonton municipal calendars

The [Whitehorse municipal calendar](https://coolcode.ca/eventradar/results/whitehorse-municipal-events/) and [Edmonton municipal calendar](https://coolcode.ca/eventradar/results/edmonton-municipal-events/) include municipal listings overlapping the next 60 local dates. The browser hides expired listings and keeps multi-day listings through the last published date. Each listed range is one entry. Prices, registration and daily opening hours come from the organizer.

Whitehorse supplies dated occurrences via its [monthly iCalendar files](https://www.whitehorse.ca/events/month/). The collector retains basic event facts and a link to the city listing. Only explicitly Whitehorse-local times appear as a clock time: some UTC-labelled events disagree with the hours on their event pages. Edmonton publishes its [public events dataset](https://data.edmonton.ca/Events/Public-Events-Calendar-Listings/64u3-c7bh) under the [City of Edmonton Open Data Terms of Use](https://www.edmonton.ca/sites/default/files/public-files/documents/Web-version2.1-OpenDataAgreement.pdf). Unknown clocks and multi-day entries remain date-based in calendar exports.

Run `python3 scripts/build.py --parser-only`, `python3 scripts/municipal_events.py` and `python3 scripts/build.py` to refresh and build. No API keys are required. The existing daily refresh checks all three publisher calendars and emits [municipal status](https://coolcode.ca/eventradar/data/municipal-status.json). The public directory and sitemap include both municipal result pages.

## Toronto Public Library programs

Open the [dated Toronto branch programs summary](https://coolcode.ca/eventradar/results/toronto-library-programs/) or [search it directly](https://coolcode.ca/eventradar/?city=toronto-library). This separate calendar downloads its data from CoolCode and exports organizer links, status and source attribution with selected showtimes. Search by program title, branch, audience, language or activity. The city calendars above continue to use Has Things independently.

Toronto Public Library publishes its [branch program feed](https://open.toronto.ca/dataset/library-branch-programs-and-events-feed/) under the [Open Government Licence – Toronto](https://open.toronto.ca/open-data-license/). The daily collector keeps starts in the next 30 Toronto calendar dates. It groups repeated copies of an event ID, retains location labels and the most restrictive full/closed registration flags, and excludes rows with conflicting start dates. Midnight entries without a clear public clock time show “Time unlisted”. Session times use America/Toronto; check the individual library listing for changes or registration. A source modification date, when available, is distinct from the time CoolCode checked it.

Run `python3 scripts/library_programs.py` followed by `python3 scripts/build.py` to refresh the checked-in data and generate the summary and sitemap. Edit `WINDOW` or the dataset resource in the collector to change the coverage. GitHub Actions runs `refresh.yml` daily at 12:32 UTC and supports manual dispatch. No API key is required. A failed publisher refresh retains that calendar’s prior snapshot and check date. Successful independent publishers can still update, and the workflow reports the failed source. The separate `schedule-guard.yml` maintains this schedule. The small [status file](https://coolcode.ca/eventradar/data/library-status.json) exposes the check time and distinct event count.

## City links and weekly counts

The CoolCode homepage city picker can use
`/eventradar/regions.json`, generated at build time from the same province
registry. Each province contains ordered pairs of city key and display label.
Use `?city=halifax#workbench` to open the matching picker and results, or
`?city=langley#workbench` for direct venue calendars. No location permission is
required. Keep old keys stable. Run the normal Python build with Node available,
test the new picker entry and publish on main through Pages.

The seven-day chart counts matching listings in the selected source, including
listings with status notices. The bars always cover the next seven local dates,
regardless of the list’s range selector. Choosing a bar sets the list to that day.
Clear it to restore the previous range. A zero means no match in the available
source. See the linked JSON for the underlying records.

## Coverage

| Province or territory | Live city feeds |
|---|---|
| British Columbia | Kamloops, Kelowna, Metro Vancouver, Nanaimo, Victoria |
| Alberta | Calgary, Edmonton, Lethbridge, Medicine Hat, Red Deer |
| Saskatchewan | Regina, Saskatoon |
| Manitoba | Winnipeg |
| Ontario | Barrie, Guelph, Hamilton, Kingston, Kitchener-Waterloo, London, Niagara, Ottawa, Peterborough, Sudbury, Thunder Bay, Toronto, Windsor |
| Quebec | Montréal, Québec, Sherbrooke |
| New Brunswick | Fredericton, Moncton |
| Nova Scotia | Halifax |
| Prince Edward Island | Charlottetown |
| Newfoundland and Labrador | St. John’s |
| Yukon | Whitehorse |
| Northwest Territories | Yellowknife |
| Nunavut | Iqaluit |

On November 19, 2026 all 37 listed city feeds returned nonempty event data with the matching Canadian city and a browser CORS header. Coverage includes each city's published venues and varies across the country. The selected city's local timezone applies to showtimes and is offered as the default for imported floating times. Registered calendar timezones take precedence. For source changes, update the city registry in `web/regions.mjs` and verify the city slug, timezone, Canadian country code and feed headers.

Import an .ics file to search events locally. Plans and imports stay in memory until you reload or leave. Download a selection as a portable .ics file. The app handles date-only entries, UTC and local dates, registered VTIMEZONE definitions, and common recurrence rules inside a bounded window. Unresolved floating times use the selected fallback zone. Calendar notices for Langley and Vancouver may require checking against the registration confirmation around timezone rule changes.

Imported events with a calendar UID are matched by UID and start time. For an event without a UID, Event Radar assigns a separate identifier using a local SHA-256 hash of the file text, its position in that file and its start time. This keeps simultaneous events from different calendars separate. Reopening identical content does not add duplicates. If you import an edited copy, events without IDs may appear twice. Use **Clear imports** before opening a replacement to remove previously imported events and their plan selections.

Builds pull the pinned [ical.js](https://github.com/kewisch/ical.js/tree/v2.2.1) parser from npm, verify SHA-512, and deliver it from the same origin under MPL 2.0.

```sh
python3 scripts/build.py
python3 -m http.server --directory dist 8000
```

## Regression checks

Pull requests that change code run logic tests and Chromium checks at this tool’s
Pages subpath, including a real control interaction and 320/390-pixel layouts.
Documentation-only pull requests skip this workflow. Publication waits for the
same checks. Test data stays in a separate job and is never packaged for Pages.

```sh
node --test tests/*.test.mjs
python3 scripts/build.py
python3 -m pip install -r tests/browser-requirements.txt
python3 -m playwright install chromium
python3 tests/browser_smoke.py
```
