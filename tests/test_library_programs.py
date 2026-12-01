from datetime import datetime, timezone
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from library_programs import collect


class LibraryTests(unittest.TestCase):
    def test_duplicate_alias_time_flags_and_boundary(self):
        now = datetime(2026,12,1,1,tzinfo=timezone.utc)  # November 30 in Toronto.
        event = dict(EventID="a"*24, Title="Chess", StartTime="2026-12-03T14:00:00", EndTime="2026-12-03T16:00:00",
                     StartDateLocal="2026-12-03", LocationName="Runnymede", Audiences="Adults", Languages="English",
                     EventTypes="Games & Sports", Status="ACTIVE", IsFull="False", RegistrationIsFull="False", RegistrationClosed="false")
        rows = [event, dict(event,LocationName="Runnymede - Closed",RegistrationClosed="true"),
                dict(event,StartDateLocal="2026-12-04"), dict(event,StartTime="2027-12-03T14:00:00")]
        result = collect(rows,now,None)
        self.assertEqual(result['meta']['count'],1)
        self.assertEqual(result['meta']['ambiguous_rows'],1)
        self.assertEqual(result['meta']['first'],"2026-11-30")
        saved = result['events'][0]
        self.assertEqual(saved['start'],'2026-12-03T14:00:00-05:00')
        self.assertEqual(saved['venues'],['Runnymede','Runnymede - Closed'])
        self.assertTrue(saved['registrationClosed'])
        self.assertFalse(saved['full'])

    def test_broken_source_cannot_publish(self):
        with self.assertRaises(ValueError):
            collect([],datetime.now(timezone.utc),None)
