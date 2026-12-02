// The monthly files publish individual occurrences. Extract factual fields only.
import ICAL from '../dist/vendor/ical.mjs';
import { readFileSync } from 'node:fs';

const calendar = new ICAL.Component(ICAL.parse(readFileSync(0, 'utf8')));
if (calendar.name !== 'vcalendar' || calendar.getFirstPropertyValue('x-wr-calname') !== 'City of Whitehorse') {
  throw new Error('Expected the City of Whitehorse calendar');
}
function stamp(component, name) {
  const value = component.getFirstPropertyValue(name);
  if (!value) return null;
  const property = component.getFirstProperty(name);
  return { day: value.toString().slice(0, 10), clock: value.isDate ? null : value.toString().slice(11, 19),
    zone: property.getParameter('tzid') || value.zone?.tzid };
}
const events = calendar.getAllSubcomponents('vevent').map(component => {
  if (['rrule', 'rdate', 'exdate'].some(name => component.hasProperty(name))) {
    throw new Error('Expected individually dated Whitehorse occurrences');
  }
  const get = name => component.getFirstPropertyValue(name);
  return { id: get('uid'), title: get('summary'), venue: get('location'), url: get('url'),
    category: get('categories'), status: get('status'), start: stamp(component, 'dtstart'), end: stamp(component, 'dtend') };
});
process.stdout.write(JSON.stringify(events));
