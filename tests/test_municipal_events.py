import sys
from datetime import date, datetime, timezone
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import json

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from municipal_events import edmonton_rows, snapshot


class MunicipalTests(TestCase):
    def test_ranges_and_missing_times(self):
        first=date(2026,12,1)
        last=date(2026,12,31)
        fixture=[{'title':'Festival', ':id':'a', 'begins':'2026-11-30','ends':'2026-12-03',
                  'start_time':'10:00 AM','end_time':'5:00 PM','event_venue':'Park'},
                 {'title':'Meeting',':id':'b','begins':'2026-12-30','start_time':'12:30 PM'}]
        with patch('municipal_events.fetch',return_value=json.dumps(fixture)):
            rows=list(edmonton_rows(first,last))
        self.assertEqual(rows[0]['start'],None)
        self.assertEqual(rows[0]['lastDay'],'2026-12-03')
        self.assertIn('T12:30:',rows[1]['start'])
        self.assertIsNone(rows[1]['end'])
        result=snapshot([*rows,*rows],first,last,datetime.now(timezone.utc),'edmonton-civic')
        self.assertEqual(result['meta']['count'],2)
        self.assertEqual(result['events'][0]['day'],'2026-11-30')
        self.assertRaises(ValueError,snapshot,[*rows,dict(rows[0],title='Conflicting')],first,last,datetime.now(timezone.utc),'edmonton-civic')
