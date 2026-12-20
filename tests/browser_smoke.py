"""Check the built app at its actual Pages subpath using deterministic data."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json, os, re, shutil, tempfile, threading
from zoneinfo import ZoneInfo
from datetime import datetime, timedelta, timezone
from playwright.sync_api import sync_playwright, expect
ROOT=Path(__file__).resolve().parents[1]
SLUG='eventradar'
class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass

def check_calendar_identity(page):
    # Two exports with the same filename and first-row start, plus a real UID
    # that used to collide with the generated placeholder for a missing UID.
    def calendar(title, uid=None):
        lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Fixture//EN', 'BEGIN:VEVENT']
        if uid:
            lines.append('UID:' + uid)
        lines.extend(['SUMMARY:' + title, 'DTSTART:20260301T190000Z', 'DTEND:20260301T200000Z',
                      'END:VEVENT', 'END:VCALENDAR', ''])
        return dict(name='events.ics', mimeType='text/calendar', buffer='\r\n'.join(lines).encode())

    files = [calendar('Reading Club'), calendar('Holiday Concert'), calendar('Piano recital', 'row-0')]
    picker = page.locator('#ical')
    picker.set_input_files(files)
    expect(page.locator('#import-status')).to_contain_text('3 new events opened')
    expect(page.locator('#import-status')).to_contain_text('no calendar ID')
    expect(page.locator('#events article')).to_have_count(3)
    for name in ('Reading Club', 'Holiday Concert', 'Piano recital'):
        page.get_by_role('button', name='Add ' + name + ' to plans', exact=True).click()
    expect(page.locator('#plan-list li')).to_have_count(3)
    with page.expect_download() as download:
        page.locator('#download').click()
    # Calendar UIDs can wrap at 75 octets.
    exported = download.value.path().read_text().replace('\n ', '')
    ids = re.findall(r'^UID:(.+)$', exported, re.M)
    assert len(ids) == len(set(ids)) == 3
    assert any(uid.startswith('import%3Arow-0%3A') for uid in ids)
    picker.set_input_files([dict(files[0], name='renamed.ics'), files[1], files[2]])
    expect(page.locator('#import-status')).to_contain_text('0 new events opened')
    expect(page.locator('#events article')).to_have_count(3)
    page.locator('#clear-imports').click()
    expect(page.locator('#events article')).to_have_count(0)
    expect(page.locator('#plan-list li')).to_have_count(0)


def main():
    with tempfile.TemporaryDirectory() as temporary:
        shutil.copytree(ROOT/'dist',Path(temporary)/SLUG)
        assets=Path(temporary)/'assets';assets.mkdir();(assets/'tool-metrics.js').write_text('')
        server=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=temporary))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
                page=browser.new_page(viewport={'width':1280,'height':900})
                errors=[];failed=[]
                page.on('pageerror',lambda error:errors.append(str(error)))
                page.on('console',lambda message:errors.append(message.text) if message.type=='error' else None)
                page.on('response',lambda response:failed.append(response.url) if response.status>=400 and response.url.startswith('http://127.0.0.1:') else None)
                feed={'city':{'slug':'vancouver','countryCode':'CA'},'items':[{'id':'test','title':'Test event','startsAt':(datetime.now(timezone.utc)+timedelta(days=1)).isoformat(),'startTimeKnown':True,'url':'https://example.org/event'}]}
                page.route(re.compile(r'https://[^/]+\.hasthings\.com/feeds/events\.json.*'),lambda route:route.fulfill(json={**feed,'city':{'slug':route.request.url.split('//')[1].split('.')[0],'countryCode':'CA'}}))
                response=page.goto(f'http://127.0.0.1:{server.server_port}/{SLUG}/')
                assert response.ok
                expect(page.get_by_role('heading',level=1)).to_have_text('Canadian events by city')
                page.locator('#when').select_option('all')
                expect(page.locator('#events article')).to_have_count(1)
                page.get_by_role('button',name='Add Test event to plans',exact=True).click()
                expect(page.locator('#download')).to_be_enabled()
                page.locator('#event-query').fill('No such fixture title')
                expect(page.locator('#events article')).to_have_count(0)
                page.locator('#event-query').fill('')
                for width,height in [(1280,900),(390,844),(320,700)]:
                    page.set_viewport_size({'width':width,'height':height})
                    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'), f'horizontal overflow at {width}px'
                page.evaluate('window.scrollTo(0,0)')
                assert page.locator('#region').bounding_box()['y'] < 700
                page.get_by_role('link', name='Browse Halifax events').click()
                expect(page.locator('#region')).to_have_value('halifax')
                expect(page.locator('#events article')).to_have_count(1)
                expect(page.locator('#plan-list li')).to_have_count(1)
                expect(page.locator('#view-heading')).to_be_focused()
                # Dated snapshot, searched and added to a plan in the ordinary city selector.
                tomorrow=(datetime.now(timezone.utc)+timedelta(days=1)).date().isoformat()
                library_event=dict(id='a'*24,day=tomorrow,title='Branch Chess',start=tomorrow+'T14:00:00-05:00',
                    end=None,venues=['Runnymede'],audiences=['Adults'],languages=['English'],
                    types=['Games'],status='active',full=True,registrationClosed=False)
                page.route('**/data/toronto-library.json',lambda route:route.fulfill(json={
                    'meta':{'checked_at':datetime.now(timezone.utc).isoformat(),'last':tomorrow,'count':1},'events':[library_event]}))
                page.locator('#region').select_option('toronto-library')
                page.locator('#event-query').fill('runnymede english')
                expect(page.locator('#events article')).to_have_count(1)
                expect(page.locator('#events')).to_contain_text('Registration full')
                expect(page.locator('#events a').first).to_have_attribute('href','https://tpl.bibliocommons.com/events/'+'a'*24)
                page.get_by_role('button',name='Add Branch Chess to plans',exact=True).click()
                expect(page.locator('#plan-list li')).to_have_count(2)
                assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                # Local hours and a specific day work independently of the original list range.
                expect(page.locator('#plan-count')).to_have_text('2')
                page.locator('#when').select_option('weekend')
                page.locator('#single-date').fill(tomorrow)
                expect(page.locator('#when')).to_have_value('day')
                page.locator('#start-slot').select_option('evening')
                expect(page.locator('#events article')).to_have_count(0)
                page.locator('#start-slot').select_option('pm')
                expect(page.locator('#events article')).to_have_count(1)
                page.locator('#clear-day').click()
                expect(page.locator('#when')).to_have_value('weekend')
                page.locator('#hide-ended').check()
                page.locator('#reset-filters').click()
                expect(page.locator('#hide-ended')).not_to_be_checked()
                expect(page.locator('#when')).to_have_value('14')
                expect(page.locator('#event-query')).to_have_value('')
                expect(page.locator('#plan-count')).to_have_text('2')
                # An invalid third-party feed leaves the requested city available for retry.
                page.route('https://winnipeg.hasthings.com/feeds/events.json', lambda route:route.fulfill(json={}))
                page.locator('#region').select_option('winnipeg')
                expect(page.locator('#events .saved-calendars a')).to_have_count(3)
                expect(page.locator('#region')).to_have_value('winnipeg')
                expect(page.locator('#refresh')).to_be_visible()
                expect(page.locator('#feed-status a')).to_have_attribute('href','https://winnipeg.hasthings.com')
                page.locator('#events .saved-calendars a').first.click()
                expect(page.locator('#region')).to_have_value('toronto-library')
                expect(page.locator('#plan-count')).to_have_text('2')
                expect(page.locator('#events article')).to_have_count(1)
                # A saved range that began yesterday still appears today. Test the ordinary picker and exports.
                local_day=datetime.now(ZoneInfo('America/Whitehorse')).date()
                yesterday=(local_day-timedelta(days=1)).isoformat()
                tomorrow=(local_day+timedelta(days=1)).isoformat()
                municipal={'id':'fixture','day':yesterday,'lastDay':tomorrow,'title':'Shipyards lights','start':None,'end':None,
                    'venue':'Shipyards Park','neighbourhood':'','category':'Special Events','url':'https://www.whitehorse.ca/event/lights/','status':'scheduled'}
                page.route('**/data/whitehorse-civic.json',lambda route:route.fulfill(json={'meta':{'key':'whitehorse-civic','count':1,'checked_at':datetime.now(timezone.utc).isoformat(),'last':tomorrow},'events':[municipal]}))
                page.locator('#region').select_option('whitehorse-civic')
                page.locator('#when').select_option('1')
                page.locator('#event-query').fill('shipyards')
                expect(page.locator('#events article')).to_have_count(1)
                expect(page.locator('#events')).to_contain_text('Check daily hours')
                page.get_by_role('button',name='Add Shipyards lights to plans').click()
                with page.expect_download():
                    page.locator('#download').click()
                assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                expect(page.locator('#days button')).to_have_count(7)
                page.locator('#start-slot').select_option('evening')
                assert page.locator('#days strong').all_inner_texts() == ['0']*7
                page.locator('#start-slot').select_option('untimed')
                # The fixture began yesterday and continues through tomorrow.
                assert page.locator('#days strong').all_inner_texts()[:3] == ['1','1','0']
                page.locator('#days button').nth(2).press('Enter')
                expect(page.locator('#events article')).to_have_count(0)
                expect(page.locator('#days button').nth(2)).to_have_attribute('aria-pressed','true')
                page.locator('#clear-day').click()
                expect(page.locator('#when')).to_have_value('1')
                expect(page.locator('#events article')).to_have_count(1)
                registry=page.request.get(f'http://127.0.0.1:{server.server_port}/{SLUG}/regions.json').json()
                keys=[key for rows in registry.values() for key,label in rows]
                assert keys==page.locator('#region optgroup option').evaluate_all('els => els.map(e => e.value)')
                page.goto(f'http://127.0.0.1:{server.server_port}/{SLUG}/?city=langley#workbench')
                expect(page.locator('#region')).to_have_value('langley')
                expect(page.locator('#filters')).to_be_hidden()
                expect(page.locator('#week')).to_be_hidden()
                expect(page.locator('#events a[href="https://www.tol.ca/arts-culture/events"]')).to_be_visible()
                check_calendar_identity(page)
                assert not errors,errors
                assert not failed,failed
                browser.close()
            print(SLUG+': subpath, interaction, JavaScript errors and mobile overflow checks passed')
        finally:server.shutdown();server.server_close()
if __name__=='__main__':main()
