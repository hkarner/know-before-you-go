import unittest
from datetime import date
from kbyg.current_advisories import parse_html, normalize, scan, HEAD, COUNTIES

TODAY=date(2026,12,26)
STATIONS=[{'id':'636','name':'Pillar Point #8','agency_station_code':'PP8','beach_name':'Pillar Point Harbor','county':'San Mateo'}]
def raw(**kw):
    return dict({'Type':'Posting','County':'San Mateo','Station Name':'Pillar Point #8','Beach':'Pillar Point Harbor','Start Date':'2026-12-23','End Date':''},**kw)

class AdvisoryTests(unittest.TestCase):
    def test_parse_schema(self):
        header='<tr>'+''.join('<th>'+h+'</th>' for h in HEAD)+'</tr>'
        self.assertEqual(parse_html('<table>'+header+'</table>'),[])
        with self.assertRaises(ValueError):parse_html('<html>Service failed</html>')
    def test_exact_scope_and_dates(self):
        e=normalize(raw(),'San Mateo',STATIONS,TODAY)
        self.assertEqual(e['station_id'],'636');self.assertIsNone(e['end_date'])
        self.assertIsNone(normalize(raw(County='Orange'),'San Mateo',STATIONS,TODAY))
        self.assertIsNone(normalize(raw(**{'Start Date':'2027-01-01'}),'San Mateo',STATIONS,TODAY))
        self.assertEqual(normalize(raw(**{'Station Name':'Pillar Point #9'}),'San Mateo',STATIONS,TODAY)['scope'],'beach-area')
        self.assertIsNone(normalize(raw(Beach='Unrelated Beach'),'San Mateo',STATIONS,TODAY))
    def test_missing_and_failure_never_clear(self):
        old=normalize(raw(),'San Mateo',STATIONS,TODAY)
        def fetch(area,year):
            if area=='San Mateo':raise OSError('unavailable')
            return []
        d=scan(STATIONS,TODAY,{'events':[old],'areas':{'San Mateo':{'checked_at':'2026-12-25T00:00Z'}}},fetch)
        self.assertIn(old,d['events']);self.assertFalse(d['areas']['San Mateo']['ok'])
        d=scan(STATIONS,TODAY,{'events':[old]},lambda a,y:[])
        self.assertIn(old,d['events'])
    def test_explicit_end(self):
        old=normalize(raw(),'San Mateo',STATIONS,TODAY)
        d=scan(STATIONS,TODAY,{'events':[old]},lambda a,y:[raw(**{'End Date':'2026-12-24'})] if a=='San Mateo' else [])
        self.assertEqual(d['events'][0]['end_date'],'2026-12-24')
