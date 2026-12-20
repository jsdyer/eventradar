import test from 'node:test';
import assert from 'node:assert/strict';
import {normalizeFeed, calendarFile, dayInZone, addDays, weekendWindow, localSlot, hasEndedOrCancelled} from '../web/model.mjs';
const raw={city:{slug:'vancouver',countryCode:'CA'},items:[{id:'one',title:'Test event',startsAt:'2026-01-02T03:00:00Z',startTimeKnown:false,url:'javascript:alert(1)'}]};
test('unknown showtimes stay unknown and links are restricted',()=>{const e=normalizeFeed(raw,'vancouver').events[0];assert.equal(e.day,'2026-01-01');assert.equal(e.start,null);assert.equal(e.url,'');});
test('wrong city or country is rejected instead of showing misleading listings',()=>{assert.throws(()=>normalizeFeed(raw,'halifax'));assert.throws(()=>normalizeFeed({...raw,city:{slug:'vancouver',countryCode:'US'}},'vancouver'));});
test('calendar export escapes content, retains attribution and marks unknown times',()=>{const e=normalizeFeed(raw,'vancouver').events[0];e.title='One, two; three\nFour';const text=calendarFile([e],Date.parse('2026-01-01T00:00:00Z'));assert.ok(text.includes('SUMMARY:One\\, two\\; three\\nFour'));assert.ok(text.includes('DTSTART;VALUE=DATE:20260101'));assert.ok(text.includes('Time unlisted'));assert.ok(text.includes('ODbL'));});
test('local dates respect half-hour zones and leap-day arithmetic',()=>{assert.equal(dayInZone(Date.parse('2026-01-01T03:15:00Z'),'America/St_Johns'),'2025-12-31');assert.equal(addDays('2024-02-28',1),'2024-02-29');});

test('municipal ranges retain the last published day and source in calendar exports', () => {
  const raw = {meta:{key:'whitehorse-civic', count:1, checked_at:'2026-12-01T20:00:00Z', last:'2026-12-31'}, events:[
    {id:'city',title:'Open house',day:'2026-12-01',lastDay:'2026-12-04',start:null,end:null,status:'scheduled',
      venue:'City Hall',category:'Government',url:'https://www.whitehorse.ca/event/fixture/'}
  ]};
  const event=normalizeFeed(raw,'whitehorse-civic').events[0];
  assert.throws(()=>normalizeFeed(raw,'edmonton-civic'));
  assert.equal(event.lastDay,'2026-12-04');
  const file=calendarFile([event]);
  assert.ok(file.includes('DTEND;VALUE=DATE:20261205'));
  assert.ok(file.includes('City of Whitehorse'));
});

test('the weekend includes today on Sunday and crosses the year boundary', () => {
  const satSun = {base:'2027-01-02',last:'2027-01-03'};
  assert.deepEqual(weekendWindow('2026-12-31'), satSun);
  assert.deepEqual(weekendWindow('2027-01-02'), satSun);
  assert.deepEqual(weekendWindow('2027-01-03'), {base:'2027-01-03',last:'2027-01-03'});
  assert.deepEqual(weekendWindow('2027-01-04'), {base:'2027-01-09',last:'2027-01-10'});
});

test('time slots follow the city clock and preserve untimed listings', () => {
  const reading = {zone:'America/Toronto', day:'2026-01-10', start:Date.parse('2026-01-10T22:00:00Z')};
  assert.equal(localSlot(reading), 'evening');
  assert.equal(localSlot({...reading, zone:'America/Vancouver'}), 'pm');
  assert.equal(localSlot({...reading, start:Date.parse('2026-01-10T17:00:00Z')}), 'pm');
  assert.equal(localSlot({...reading, start:Date.parse('2026-01-10T16:59:00Z')}), 'am');
  assert.equal(localSlot({...reading, start:null}), 'untimed');
  assert.equal(localSlot({...reading, allDay:true}), 'untimed');
  assert.equal(localSlot({...reading, lastDay:'2026-01-12'}), 'untimed');
});

test('hiding ended shows preserves unknown end times and registration notices', () => {
  assert.equal(hasEndedOrCancelled({start:1, end:null}, 100), false);
  assert.equal(hasEndedOrCancelled({end:100}, 100), true);
  assert.equal(hasEndedOrCancelled({registration:'Registration full', end:101}, 100), false);
  assert.equal(hasEndedOrCancelled({status:'canceled'}, 100), true);
  assert.equal(hasEndedOrCancelled({status:'ended'}, 100), true);
});
