import { addDays, calendarFile, dayInZone, importCalendar, normalizeFeed, regions, localSlot, weekendWindow, hasEndedOrCancelled } from './model.mjs?v=festival';

import { provinces } from './regions.mjs';

const get = id => document.getElementById(id);
const status = get('feed-status');
const results = get('events');
const when = get('when');
const query = get('event-query');
const category = get('category');
const refresh = get('refresh');
const startSlot = get('start-slot');
const hideEnded = get('hide-ended');
const dateInput = get('single-date');
const cityPicker = get('region');
const importStatus = get('import-status');
const plan = new Map();
const imports = new Map();
const feeds = new Map();
let region = 'vancouver';
let pageLimit = 25;
let selectedDay = '';
let previousRange = '14';

function element(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function button(text, callback, cls = 'pill') {
  const node = element('button', text, cls);
  node.type = 'button';
  node.addEventListener('click', callback);
  return node;
}

function link(text, url) {
  const node = element('a', text);
  node.href = url;
  if (url.startsWith('https:')) {
    node.rel = 'noopener noreferrer';
    node.target = '_blank';
  }
  return node;
}

function human(value) {
  return value.replace(/-/g, ' ').replace(/^./, first => first.toUpperCase());
}

function setStatus(text, error = false, more) {
  status.textContent = text;
  status.dataset.error = String(error);
  if (more) status.append(' ', more);
}

function parseDay(isoDay) {
  return Date.parse(isoDay + 'T12:00:00Z');
}

const readableDate = new Intl.DateTimeFormat('en-CA', { timeZone: 'UTC', weekday: 'short', month: 'short', day: 'numeric' });
const clockFormatters = new Map();
function formatTime(epoch, zone, withZone = false) {
  const key = zone + ':' + withZone;
  if (!clockFormatters.has(key)) clockFormatters.set(key, new Intl.DateTimeFormat('en-CA', {
    timeZone: zone, hour: 'numeric', minute: '2-digit', timeZoneName: withZone ? 'short' : undefined,
  }));
  return clockFormatters.get(key).format(epoch);
}

function timeText(event) {
  if (event.lastDay && event.lastDay > event.day) return 'Check daily hours';
  if (event.start == null) return event.allDay ? 'All day' : 'Time unlisted';
  return formatTime(event.start, event.zone, true);
}

function planButton(event, control) {
  const selected = plan.has(event.id);
  control.setAttribute('aria-pressed', String(selected));
  control.textContent = selected ? 'Remove' : 'Add to plans';
  control.setAttribute('aria-label', (selected ? 'Remove ' : 'Add ') + event.title + (selected ? ' from plans' : ' to plans'));
}

function eventCard(event) {
  const card = element('article', undefined, 'card');
  const whenBox = element('div', undefined, 'when-box');
  const time = element('time', readableDate.format(parseDay(event.day)));
  if (event.lastDay && event.lastDay > event.day) time.textContent += ' – ' + readableDate.format(parseDay(event.lastDay));
  time.dateTime = event.start == null ? event.day : new Date(event.start).toISOString();
  whenBox.append(time, element('span', timeText(event), 'fine'));

  const info = element('div');
  info.append(element('h3', event.title));
  const venue = element('p', [event.venue, event.category && human(event.category), event.place].filter(Boolean).join(' · '), 'event-meta');
  if (venue.textContent) info.append(venue);
  const badges = [];
  if (event.registration) badges.push(event.registration);
  if (!['scheduled', 'confirmed'].includes(event.status)) badges.push(human(event.status));
  if (event.confidence === 'single-source') badges.push('Single source');
  if (badges.length) info.append(element('span', badges.join(' · '), 'badge'));

  const actions = element('div', undefined, 'event-actions');
  if (event.tickets && event.url !== event.tickets) actions.append(link('Organizer / tickets ↗', event.tickets));
  if (event.url) actions.append(link(event.source + ' ↗', event.url));
  const control = button('', () => {
    if (plan.has(event.id)) plan.delete(event.id);
    else plan.set(event.id, event);
    planButton(event, control);
    renderPlan();
  });
  planButton(event, control);
  control.disabled = ['cancelled', 'canceled', 'postponed'].includes(event.status) && !plan.has(event.id);
  actions.append(control);
  card.append(whenBox, info, actions);
  return card;
}

function compare(a, b) {
  return a.day.localeCompare(b.day) || (a.start ?? Infinity) - (b.start ?? Infinity) || a.title.localeCompare(b.title);
}

function renderPlan() {
  const events = [...plan.values()].sort(compare);
  get('download').disabled = !events.length;
  get('plan-count').textContent = events.length;
  get('see-plan').classList.toggle('has-plans', events.length > 0);
  const list = get('plan-list');
  list.replaceChildren(...events.map(event => {
    const row = element('li', readableDate.format(parseDay(event.day)) + ' · ' + event.title + ' · ' + timeText(event));
    const remove = button('Remove', () => {
      plan.delete(event.id);
      renderPlan();
      render();
      get('plan-heading').focus();
    });
    remove.setAttribute('aria-label', 'Remove ' + event.title + ' from plans');
    row.append(remove);
    return row;
  }));
}

function filterEvents(events, allDates = false) {
  const regionZone = regions[region]?.zone;
  const terms = query.value.toLowerCase().trim().split(/\s+/);
  const selectedCategory = category.value;
  const now = Date.now();
  const dates = new Map();
  return events.filter(event => {
    if (hideEnded.checked && hasEndedOrCancelled(event, now)) return false;
    const zone = regionZone || event.zone;
    if (!dates.has(zone)) {
      const base = dayInZone(now, zone);
      const range = allDates ? 'all' : when.value;
      dates.set(zone, range === 'weekend' ? weekendWindow(base) :
        { base, last: range === 'all' ? null : addDays(base, Number(range) - 1) });
    }
    const { base, last } = dates.get(zone);
    const matchesDate = (region === 'imported' && when.value === 'all' || (event.lastDay || event.day) >= base) && (!last || event.day <= last);
    const searchable = [event.title, event.venue, event.category, ...event.tags].join(' ').toLowerCase();
    const finished = regions[region]?.publisher && event.end != null && event.end <= now;
    return matchesDate && !finished && (!startSlot.value || localSlot(event) === startSlot.value) && (!selectedCategory || selectedCategory === event.category) && terms.every(term => searchable.includes(term));
  }).sort(compare);
}

function updateCategories(events) {
  const selected = category.value;
  const unique = [...new Set(events.map(event => event.category))].sort();
  category.replaceChildren(new Option('All categories', ''), ...unique.map(value => new Option(human(value), value)));
  if (unique.includes(selected)) category.value = selected;
}

function covers(event, day) {
  return event.day <= day && day <= (event.lastDay || event.day);
}

function drawWeek(events) {
  const today = dayInZone(Date.now(), regions[region].zone);
  const days = Array.from({length:7}, (_, offset) => addDays(today, offset));
  const counts = days.map(day => events.filter(event => covers(event, day)).length);
  const peak = Math.max(1, ...counts);
  const holder = get('days');
  get('week-title').textContent = regions[region].name + ' · next seven days';
  get('week-data').href = regions[region].url;
  get('week').hidden = false;
  dateInput.min = today;
  dateInput.value = selectedDay;
  get('clear-day').hidden = !selectedDay;
  holder.replaceChildren(...days.map((day, i) => {
    const control = button('', () => {
      selectDay(selectedDay === day ? '' : day);
      holder.children[i].focus({preventScroll:true});
    }, 'day');
    const date = new Date(parseDay(day));
    const label = readableDate.format(date);
    control.setAttribute('aria-label', label + ' · ' + counts[i] + ' listings');
    control.setAttribute('aria-pressed', String(selectedDay === day));
    const chart = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    chart.setAttribute('viewBox','0 0 40 42');
    chart.setAttribute('aria-hidden','true');
    const bar = document.createElementNS(chart.namespaceURI, 'rect');
    const height = counts[i] ? Math.max(1, Math.round(40 * counts[i] / peak)) : 0;
    for (const [name,value] of Object.entries({x:6,y:41-height,width:28,height,rx:2})) bar.setAttribute(name,value);
    chart.append(bar);
    control.append(element('strong',counts[i]), chart,
      element('span', i ? date.toLocaleDateString('en-CA',{weekday:'short',timeZone:'UTC'}) : 'Today'),
      element('span',date.toLocaleDateString('en-CA',{month:'short',day:'numeric',timeZone:'UTC'})));
    return control;
  }));
}

function selectDay(day) {
  if (day && !selectedDay) previousRange = when.value;
  selectedDay = day;
  pageLimit = 25;
  render();
}

dateInput.addEventListener('change', () => {
  if (dateInput.reportValidity()) selectDay(dateInput.value);
});

get('clear-day').addEventListener('click', () => {
  selectDay('');
  get('days').firstElementChild?.focus();
});

function render() {
  results.replaceChildren();
  get('paging').hidden = true;
  get('see-events').hidden = true;
  get('count').textContent = '';
  get('week').hidden = true;
  if (region === 'langley') {
    setStatus('Langley has separate calendars. Open one below or import a calendar file to plan your visit.');
    const choices = element('div', undefined, 'panel venue-links');
    for (const item of get('langley-venues').querySelectorAll('a')) choices.append(item.cloneNode(true));
    const nearby = link('Browse Metro Vancouver events', '?city=vancouver#workbench');
    nearby.addEventListener('click', event => openCity(event, 'vancouver'));
    choices.append(nearby);
    results.append(choices);
    return;
  }
  const source = feeds.get(region);
  const library = region === 'toronto-library';
  const municipal = regions[region]?.publisher;
  const directory = regions[region]?.directory || (regions[region]?.url ? new URL(regions[region].url).origin : null);
  if (region !== 'imported' && !source?.data) {
    if (source?.error) {
      setStatus('These listings are unavailable. Try again or open the publisher’s directory.', true, link('Open source directory ↗', directory));
      const alternatives = element('aside', undefined, 'panel saved-calendars');
      alternatives.append(element('h3', 'Explore a saved calendar'));
      const links = element('div', undefined, 'shortcuts');
      for (const key of ['toronto-library', 'edmonton-civic', 'whitehorse-civic']) {
        if (key === region) continue;
        const choice = link(regions[key].name, '?city=' + key + '#workbench');
        choice.addEventListener('click', event => openCity(event, key));
        links.append(choice);
      }
      alternatives.append(links);
      results.append(alternatives);
    } else setStatus('Opening the ' + regions[region].name + ' event feed…');
    return;
  }
  const list = region === 'imported' ? [...imports.values()] : source.data.events;
  updateCategories(list);
  const local = region === 'imported' ? [] : filterEvents(list, true);
  if (region !== 'imported') drawWeek(local);
  const option = when.querySelector('[value="day"]');
  if (selectedDay) {
    if (!option) when.add(new Option('', 'day'));
    when.querySelector('[value="day"]').textContent = readableDate.format(parseDay(selectedDay));
    when.value = 'day';
  } else if (option) {
    if (when.value === 'day') when.value = previousRange;
    option.remove();
  }
  const matches = selectedDay ? local.filter(event => covers(event, selectedDay)) : filterEvents(list);
  const noun = matches.length === 1 ? ' event' : ' events';
  get('count').textContent = matches.length + noun;
  get('see-events').textContent = matches.length ? 'See ' + matches.length + noun + ' ↓' : 'No matches';
  get('see-events').hidden = !matches.length;
  let note = matches.length ? matches.length + noun + ' match.' : 'No events match these filters.';
  if (selectedDay) note = readableDate.format(parseDay(selectedDay)) + ' · ' + note;
  if (when.value === 'weekend' && regions[region]) {
    const range = weekendWindow(dayInZone(Date.now(), regions[region].zone));
    const label = d => readableDate.format(parseDay(d));
    note = (range.base === range.last ? label(range.last) : label(range.base) + ' – ' + label(range.last)) + ' · ' + note;
  }
  if (source?.data && !list.length) note = municipal ? 'The city calendar has no listed events in the saved window.' : library ? 'The saved window has no library program starts.' : 'The city feed currently lists no showtimes.';
  if (region === 'imported' && !list.length) note = 'No local events loaded. Open a calendar file below.';
  if (source?.loading) note += ' Refreshing…';
  if (source?.error) note += ' Refresh failed; showing the previous feed.';
  if (source?.data?.stamp) note += (municipal ? ' City calendar checked ' : library ? ' Library snapshot checked ' : ' Feed generated ') + new Intl.DateTimeFormat('en-CA', { dateStyle: 'medium', timeStyle: 'short', timeZone: regions[region].zone }).format(source.data.stamp) + ' local time.';
  if (source?.data?.windowEnd) {
    note += (municipal ? ' Calendar window through ' : ' Includes programs starting through ') + source.data.windowEnd + '.';
    if (source.data.sourceModified) note += ' Publisher file dated ' + dayInZone(Date.parse(source.data.sourceModified), regions[region].zone) + '.';
    if (Date.now() - source.data.stamp > 2 * 86400000) note += ' This snapshot is over two days old.';
    note += municipal ? ' Check hours and availability with the organizer.' : ' Check availability and venue changes on the individual library listing.';
  }
  if (source?.data?.windowDays) note += ' Source window: ' + source.data.windowDays + ' days.';
  if (source?.data?.truncated) note += ' The source capped this feed. Later events may be missing.';
  setStatus(note, Boolean(source?.error), source?.data ? link(municipal ? 'Check the municipal calendar ↗' : library ? 'Check Toronto Public Library ↗' : 'Check the city directory ↗', directory) : null);
  results.append(...matches.slice(0, pageLimit).map(eventCard));
  get('paging').hidden = pageLimit >= matches.length;
}

async function loadFeed(key, force = false) {
  if (!regions[key]?.url) return;
  const previous = feeds.get(key);
  if (previous?.loading || !force && previous?.data && Date.now() - previous.received < 180_000) return;
  const state = { data: previous?.data, loading: true, error: false };
  feeds.set(key, state);
  if (region === key) render();
  try {
    const response = await fetch(regions[key].url, {
      signal: AbortSignal.timeout(12000), referrerPolicy: 'no-referrer', credentials: 'omit',
    });
    if (!response.ok) throw new Error('HTTP ' + response.status);
    state.data = normalizeFeed(await response.json(), key);
    state.received = Date.now();
  } catch {
    state.error = true;
  } finally {
    state.loading = false;
    if (region === key) render();
  }
}

function switchRegion(key) {
  if (key !== 'imported' && !Object.hasOwn(regions, key)) return;
  region = key;
  selectedDay = '';
  when.querySelector('[value="day"]')?.remove();
  get('filters').hidden = key === 'langley';
  query.value = '';
  category.value = '';
  startSlot.value = '';
  hideEnded.checked = false;
  when.value = key === 'imported' ? 'all' : '14';
  pageLimit = 25;
  cityPicker.value = key;
  const url = new URL(location.href);
  if (key !== 'toronto-library' && !regions[key]?.publisher) url.searchParams.delete('q');
  if (key === 'vancouver' || key === 'imported') url.searchParams.delete('city');
  else url.searchParams.set('city', key);
  if (url.href !== location.href) history.replaceState(null, '', url);
  const source = get('source-feed');
  source.href = regions[key]?.directory || regions[key]?.url || 'https://hasthings.com/';
  source.textContent = regions[key]?.url ? regions[key].name + ' listings feed' : 'Canadian city directory';
  if (key === 'langley') {
    source.href = '#langley-venues';
    source.textContent = 'Langley venue calendars';
  }
  refresh.hidden = !regions[key]?.url;
  refresh.textContent = regions[key]?.publisher ? 'Reload city snapshot' : key === 'toronto-library' ? 'Reload library snapshot' : 'Refresh live listings';
  get('view-heading').textContent = key === 'imported' ? 'My imported calendars' : regions[key].name + ' events';
  const supportFilters = key !== 'langley';
  for (const control of [query, when, category, startSlot, hideEnded]) control.disabled = !supportFilters;
  render();
  loadFeed(key);
}

async function openCalendars(files) {
  const input = get('ical');
  const zone = get('zone').value;
  input.disabled = true;
  importStatus.textContent = 'Reading calendar files…';
  try {
    const { default: ICAL } = await import('./vendor/ical.mjs');
    const notes = [];
    let count = 0;
    let skipped = 0;
    let limited = false;
    let missingUid = false;
    for (const file of [...files].slice(0, 8)) {
      if (file.size > 2_000_000) {
        notes.push(file.name + ' exceeds 2 MB.');
        continue;
      }
      try {
        const data = await importCalendar(await file.text(), ICAL, zone);
        const additions = data.events.filter(event => !imports.has(event.id)).length;
        if (imports.size + additions > 5000) {
          notes.push('The tab holds up to 5,000 imported events. Clear imports or choose a smaller file.');
          break;
        }
        for (const event of data.events) imports.set(event.id, event);
        count += additions;
        missingUid ||= data.missingUid > 0;
        skipped += data.skipped;
        limited ||= data.limited;
      } catch (error) {
        notes.push(file.name + ': ' + error.message);
      }
    }
    if (missingUid) notes.push('Some events have no calendar ID. We keep them separate across different files, so edited copies may show duplicates.');
    if (files.length > 8) notes.push('Only the first eight files were read.');
    if (limited) notes.push('Some recurring series reached the expansion limit.');
    if (skipped) notes.push(skipped + ' invalid or unsupported entries skipped.');
    importStatus.textContent = [count + ' new events opened. Recurrences are shown up to 120 days ahead.', ...notes].join(' ');
    if (imports.size) switchRegion('imported');
  } catch {
    importStatus.textContent = 'The calendar parser did not load. Reload and try again.';
  } finally {
    input.disabled = false;
    input.value = '';
    get('clear-imports').disabled = !imports.size;
  }
}

function downloadPlans() {
  const url = URL.createObjectURL(new Blob([calendarFile([...plan.values()].sort(compare))], { type: 'text/calendar;charset=utf-8' }));
  const anchor = element('a');
  anchor.download = 'event-radar.ics';
  anchor.href = url;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
}

cityPicker.replaceChildren();
const zones = new Map();
for (const [province, cities] of Object.entries(provinces)) {
  const group = document.createElement('optgroup');
  group.label = province;
  for (const [key] of cities) {
    const city = regions[key];
    group.append(new Option(city.name + (city.url ? '' : ' · venue calendars'), key));
    if (!zones.has(city.zone)) zones.set(city.zone, city.zone.split('/')[1].replaceAll('_', ' '));
  }
  cityPicker.append(group);
}
cityPicker.append(new Option('My imported calendars', 'imported'));
get('zone').replaceChildren(...[...zones].sort((a, b) => a[1].localeCompare(b[1])).map(([id, label]) => new Option(label, id)));
get('zone').value = regions.vancouver.zone;
cityPicker.addEventListener('change', () => {
  const city = regions[cityPicker.value];
  if (city) get('zone').value = city.zone;
  switchRegion(cityPicker.value);
});
get('reset-filters').addEventListener('click', () => {
  query.value = '';
  category.value = '';
  startSlot.value = '';
  hideEnded.checked = false;
  when.value = region === 'imported' ? 'all' : '14';
  selectDay('');
  query.focus({preventScroll:true});
});
for (const control of [query, category, when, startSlot, hideEnded]) control.addEventListener('input', () => {
  if (control === when) selectedDay = '';
  pageLimit = 25;
  render();
});
get('more').addEventListener('click', () => {
  const previous = pageLimit;
  pageLimit += 25;
  render();
  results.children[previous]?.querySelector('button')?.focus();
});
function openCity(event, key) {
  if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
  event.preventDefault();
  cityPicker.value = key;
  cityPicker.dispatchEvent(new Event('change'));
  get('view-heading').focus();
}
document.querySelector('.example-city').addEventListener('click', event => openCity(event, 'halifax'));
refresh.addEventListener('click', () => loadFeed(region, true));
get('download').addEventListener('click', downloadPlans);
get('ical').addEventListener('change', event => openCalendars(event.target.files));
get('clear-imports').addEventListener('click', () => {
  for (const id of imports.keys()) plan.delete(id);
  imports.clear();
  get('clear-imports').disabled = true;
  importStatus.textContent = 'Local calendar files cleared.';
  renderPlan();
  render();
});
const initial = new URLSearchParams(location.search).get('city');
const initialCity = Object.hasOwn(regions, initial) ? initial : 'vancouver';
get('zone').value = regions[initialCity].zone;
switchRegion(initialCity);
if (initialCity === 'toronto-library' || regions[initialCity]?.publisher) {
  const initialParams = new URLSearchParams(location.search);
  query.value = (initialParams.get('q') || '').slice(0, 160);
  if (regions[initialCity]?.publisher && initialParams.get('when') === 'all') when.value = 'all';
  render();
}
